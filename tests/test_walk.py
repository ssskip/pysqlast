"""Tests for the pure-Python walk / find / find_all helpers."""
import pysqlast


def test_walk_yields_self_first():
    nodes = list(pysqlast.walk({"a": 1}))
    assert nodes[0] == {"a": 1}


def test_walk_scalar():
    assert list(pysqlast.walk(42)) == [42]
    assert list(pysqlast.walk("x")) == ["x"]
    assert list(pysqlast.walk(None)) == [None]


def test_walk_descends_into_lists_and_dicts():
    tree = {"k": [{"a": 1}, {"a": 2}]}
    seen = list(pysqlast.walk(tree))
    assert {"a": 1} in seen
    assert {"a": 2} in seen
    assert 1 in seen and 2 in seen


def test_find_returns_first_match():
    tree = {"a": [{"x": 1}, {"x": 2}, {"x": 3}]}
    hit = pysqlast.find(tree, lambda n: isinstance(n, dict) and n.get("x") == 2)
    assert hit == {"x": 2}


def test_find_returns_none_when_no_match():
    assert pysqlast.find({"a": 1}, lambda n: n == "missing") is None


def test_find_all_returns_all_matches():
    tree = {"a": [{"x": 1}, {"x": 2}, {"x": 1}]}
    hits = pysqlast.find_all(tree, lambda n: isinstance(n, dict) and n.get("x") == 1)
    assert len(hits) == 2


def test_walk_on_real_ast_finds_identifiers():
    ast = pysqlast.parse_one("SELECT a, b FROM t WHERE a > 1")
    idents = pysqlast.find_all(
        ast, lambda n: isinstance(n, dict) and "Identifier" in n
    )
    # a, b, a (in WHERE) — at least 2 distinct identifier nodes
    assert len(idents) >= 2


def test_walk_on_real_ast_finds_value_literals():
    ast = pysqlast.parse_one("SELECT 1, 2, 3")
    values = pysqlast.find_all(
        ast, lambda n: isinstance(n, dict) and "Value" in n
    )
    assert len(values) >= 3
