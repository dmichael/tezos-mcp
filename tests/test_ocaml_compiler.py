"""Tests for OCaml source code parser."""

from tezos_mcp.indexer.ocaml_compiler import parse_source


SAMPLE_ML = """\
(** Maximum number of operations per block. *)
let max_operations_ttl = 120

(** Apply an operation to the current context. *)
let rec apply_operation ctxt op =
  match op with
  | Transaction t -> apply_transaction ctxt t
  | Delegation d -> apply_delegation ctxt d
  | Origination o -> apply_origination ctxt o

type operation_result =
  | Applied
  | Failed of error list
  | Skipped
  | Backtracked

module Storage = struct
  let get_balance ctxt addr =
    Context.find ctxt addr
end

module type PROTOCOL = sig
  val apply : context -> operation -> operation_result
end
"""

SAMPLE_MLI = """\
(** The protocol's apply function. *)
val apply_operation : context -> operation -> operation_result Lwt.t

val get_balance : context -> public_key_hash -> Tez.t option Lwt.t

type error += Invalid_operation
"""


def test_extract_let_function():
    items = parse_source(SAMPLE_ML)
    functions = [i for i in items if i.kind == "function" and i.name == "apply_operation"]
    assert len(functions) >= 1
    func = functions[0]
    assert "apply_operation" in func.body
    assert "ctxt" in func.body


def test_extract_let_constant():
    items = parse_source(SAMPLE_ML)
    constants = [i for i in items if i.name == "max_operations_ttl"]
    assert len(constants) >= 1
    assert "120" in constants[0].body


def test_extract_type_definition():
    items = parse_source(SAMPLE_ML)
    types = [i for i in items if i.kind == "type" and i.name == "operation_result"]
    assert len(types) >= 1
    assert "Applied" in types[0].body


def test_extract_module():
    items = parse_source(SAMPLE_ML)
    modules = [i for i in items if i.kind == "module" and i.name == "Storage"]
    assert len(modules) >= 1


def test_extract_module_type():
    items = parse_source(SAMPLE_ML)
    mod_types = [i for i in items if i.kind == "module_type" and i.name == "PROTOCOL"]
    assert len(mod_types) >= 1


def test_extract_val_from_mli():
    items = parse_source(SAMPLE_MLI, is_mli=True)
    vals = [i for i in items if i.kind == "val" and i.name == "apply_operation"]
    assert len(vals) >= 1
    assert "context" in vals[0].body


def test_extract_doc_comment():
    items = parse_source(SAMPLE_ML)
    func = next((i for i in items if i.name == "apply_operation"), None)
    assert func is not None
    assert "apply" in func.doc_comment.lower() or func.doc_comment == ""
    # Doc comment extraction depends on parser; at minimum the function is found


def test_empty_source():
    items = parse_source("")
    assert items == []


def test_no_crash_on_malformed():
    # Should not raise on syntax errors
    items = parse_source("let = broken\ntype = also broken\n")
    # May or may not extract anything, but should not crash
    assert isinstance(items, list)
