"""Tests for protocol amendment history and lookups."""

from tezos_mcp.protocols import (
    PROTOCOLS,
    get_current_protocol,
    get_protocol_by_name,
    get_protocol_by_number,
    get_recent_protocol_dirs,
    list_protocols,
)


def test_protocols_chronological_order():
    """Protocols should be in order by number."""
    numbers = [p.number for p in PROTOCOLS]
    assert numbers == sorted(numbers)


def test_protocols_unique_names():
    """Every protocol name should be unique."""
    names = [p.name for p in PROTOCOLS]
    assert len(names) == len(set(names))


def test_get_current_protocol():
    current = get_current_protocol()
    assert current.name == "tallinn"
    assert current.number == 20


def test_get_protocol_by_name():
    p = get_protocol_by_name("paris")
    assert p is not None
    assert p.number == 16
    assert "data availability layer" in " ".join(p.features).lower()


def test_get_protocol_by_name_case_insensitive():
    assert get_protocol_by_name("Paris") is not None
    assert get_protocol_by_name("PARIS") is not None


def test_get_protocol_by_name_unknown():
    assert get_protocol_by_name("nonexistent") is None


def test_get_protocol_by_number():
    p = get_protocol_by_number(9)
    assert p is not None
    assert p.name == "ithaca"


def test_list_protocols():
    protocols = list_protocols()
    assert len(protocols) == 20
    assert protocols[0].name == "athens"
    assert protocols[-1].name == "tallinn"


def test_proto_dir():
    p = get_protocol_by_name("paris")
    assert p.proto_dir == "src/proto_019_PtParisB/lib_protocol"


def test_recent_protocol_dirs():
    dirs = get_recent_protocol_dirs(3)
    assert "proto_alpha" in dirs
    assert len(dirs) == 4  # 3 recent + alpha


def test_recent_protocol_dirs_depth_1():
    dirs = get_recent_protocol_dirs(1)
    assert len(dirs) == 2  # 1 recent + alpha
    assert "proto_alpha" in dirs
