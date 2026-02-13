"""Tests for Pydantic input validation models."""

import pytest
from pydantic import ValidationError

from tezos_mcp.models import (
    ConstantLookupInput,
    FunctionAnalysisInput,
    GuidanceInput,
    SearchInput,
    TzipSearchInput,
)


class TestSearchInput:
    def test_valid_basic(self):
        m = SearchInput(query="tenderbake consensus")
        assert m.query == "tenderbake consensus"
        assert m.protocol is None
        assert m.limit == 5

    def test_valid_with_protocol(self):
        m = SearchInput(query="slashing", protocol="paris")
        assert m.protocol == "paris"

    def test_protocol_case_insensitive(self):
        m = SearchInput(query="test", protocol="Paris")
        assert m.protocol == "paris"

    def test_invalid_protocol(self):
        with pytest.raises(ValidationError, match="Unknown protocol"):
            SearchInput(query="test", protocol="nonexistent")

    def test_empty_query_rejected(self):
        with pytest.raises(ValidationError):
            SearchInput(query="")

    def test_limit_bounds(self):
        m = SearchInput(query="test", limit=50)
        assert m.limit == 50
        with pytest.raises(ValidationError):
            SearchInput(query="test", limit=0)
        with pytest.raises(ValidationError):
            SearchInput(query="test", limit=51)

    def test_alpha_protocol(self):
        m = SearchInput(query="test", protocol="alpha")
        assert m.protocol == "alpha"


class TestTzipSearchInput:
    def test_valid(self):
        m = TzipSearchInput(query="token standard")
        assert m.tzip_number is None

    def test_with_tzip_number(self):
        m = TzipSearchInput(query="FA2", tzip_number=12)
        assert m.tzip_number == 12

    def test_invalid_tzip_number(self):
        with pytest.raises(ValidationError):
            TzipSearchInput(query="test", tzip_number=0)


class TestConstantLookupInput:
    def test_valid(self):
        m = ConstantLookupInput(constant_name="max_operations_ttl")
        assert m.constant_name == "max_operations_ttl"

    def test_valid_uppercase(self):
        m = ConstantLookupInput(constant_name="MAX_OPERATIONS_TTL")
        assert m.constant_name == "MAX_OPERATIONS_TTL"

    def test_invalid_name(self):
        with pytest.raises(ValidationError):
            ConstantLookupInput(constant_name="123bad")

    def test_with_protocol(self):
        m = ConstantLookupInput(constant_name="blocks_per_cycle", protocol="paris")
        assert m.protocol == "paris"


class TestFunctionAnalysisInput:
    def test_valid(self):
        m = FunctionAnalysisInput(function_name="apply_operation")
        assert m.function_name == "apply_operation"

    def test_invalid_uppercase(self):
        with pytest.raises(ValidationError):
            FunctionAnalysisInput(function_name="Apply")


class TestGuidanceInput:
    def test_valid(self):
        m = GuidanceInput(topic="baking")
        assert m.topic == "baking"

    def test_empty_rejected(self):
        with pytest.raises(ValidationError):
            GuidanceInput(topic="")
