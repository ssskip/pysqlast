"""Tests for pysqlast.columns()."""
import pysqlast


def test_unqualified_columns():
    out = pysqlast.columns("SELECT a, b, c FROM t")
    assert set(out) >= {"a", "b", "c"}


def test_qualified_columns():
    out = pysqlast.columns("SELECT u.id, u.name FROM users u")
    assert set(out) >= {"u.id", "u.name"}


def test_columns_from_where_clause():
    out = pysqlast.columns("SELECT 1 FROM t WHERE x = 1 AND y > 2")
    assert {"x", "y"} <= set(out)


def test_columns_from_group_by_and_having():
    out = pysqlast.columns(
        "SELECT category, count(*) FROM t GROUP BY category HAVING count(*) > 1"
    )
    assert "category" in out


def test_columns_from_order_by():
    out = pysqlast.columns("SELECT a FROM t ORDER BY b DESC, c ASC")
    assert {"a", "b", "c"} <= set(out)


def test_unique_default():
    out = pysqlast.columns("SELECT x, x, x FROM t")
    assert out.count("x") == 1


def test_unique_false_keeps_duplicates():
    out = pysqlast.columns("SELECT x, x FROM t", unique=False)
    assert out.count("x") >= 2


def test_compound_identifier_join_dot():
    # CompoundIdentifier of 3 parts is joined with dots
    out = pysqlast.columns(
        "SELECT db.schema.tbl.col FROM x", dialect="bigquery"
    )
    assert "db.schema.tbl.col" in out


def test_columns_in_case_expression():
    out = pysqlast.columns(
        "SELECT CASE WHEN status = 'ok' THEN x ELSE y END FROM t"
    )
    assert {"status", "x", "y"} <= set(out)


def test_columns_inside_function_args():
    out = pysqlast.columns("SELECT coalesce(a, b, 0) FROM t")
    assert {"a", "b"} <= set(out)
