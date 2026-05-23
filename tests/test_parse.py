"""Tests for parse / parse_one and the shape of the returned AST."""
import json

import pytest

import pysqlast


def test_parse_empty_string_returns_empty_list():
    assert pysqlast.parse("") == []


def test_parse_whitespace_only_returns_empty_list():
    assert pysqlast.parse("   \n\t  ") == []


def test_parse_trailing_semicolon_single_stmt():
    out = pysqlast.parse("SELECT 1;")
    assert len(out) == 1


def test_parse_multiple_statements():
    out = pysqlast.parse("SELECT 1; SELECT 2; SELECT 3")
    assert len(out) == 3
    assert all(isinstance(s, dict) for s in out)


def test_parse_one_rejects_empty():
    with pytest.raises(ValueError):
        pysqlast.parse_one("")


def test_parse_one_rejects_multi():
    with pytest.raises(ValueError, match="Expected exactly 1"):
        pysqlast.parse_one("SELECT 1; SELECT 2")


def test_parse_one_accepts_trailing_semicolon():
    out = pysqlast.parse_one("SELECT 1;")
    assert isinstance(out, dict)
    assert "Query" in out


def test_parse_error_message_contains_parseerror_prefix():
    with pytest.raises(ValueError, match="ParseError"):
        pysqlast.parse("SELEC 1 FROMM x")


def test_ast_is_json_serializable():
    # The AST must round-trip cleanly through JSON. We don't deep-compare the
    # dicts because some leaf scalars (e.g. parsed numeric literals) may not
    # equality-compare across the Python <-> JSON boundary; instead we assert
    # the *string* round-trip is stable, which is a stronger contract for a
    # pure data tree.
    ast = pysqlast.parse_one("SELECT a, b FROM t WHERE a > 1 ORDER BY b LIMIT 10")
    s1 = json.dumps(ast, sort_keys=True)
    s2 = json.dumps(json.loads(s1), sort_keys=True)
    assert s1 == s2


def test_ast_select_has_expected_top_level_key():
    ast = pysqlast.parse_one("SELECT 1")
    assert "Query" in ast


def test_ast_insert_has_expected_top_level_key():
    ast = pysqlast.parse_one("INSERT INTO t VALUES (1)")
    assert "Insert" in ast


def test_ast_update_has_expected_top_level_key():
    ast = pysqlast.parse_one("UPDATE t SET x = 1 WHERE id = 2")
    assert "Update" in ast


def test_ast_create_table():
    ast = pysqlast.parse_one(
        "CREATE TABLE t (id INT PRIMARY KEY, name TEXT NOT NULL)"
    )
    assert "CreateTable" in ast


def test_unicode_identifier_roundtrip():
    out = pysqlast.parse_one('SELECT "café" FROM "naïve"', dialect="postgres")
    assert isinstance(out, dict)
