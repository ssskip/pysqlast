"""Tests for pysqlast.tables()."""
import pytest

import pysqlast


def test_simple_select():
    assert pysqlast.tables("SELECT * FROM users") == ["users"]


def test_qualified_name():
    assert pysqlast.tables("SELECT * FROM analytics.events") == ["analytics.events"]


def test_three_part_name():
    out = pysqlast.tables(
        "SELECT * FROM mydb.analytics.events", dialect="bigquery"
    )
    assert out == ["mydb.analytics.events"]


def test_join():
    out = pysqlast.tables(
        "SELECT u.id FROM users u JOIN orders o ON o.uid = u.id"
    )
    assert set(out) == {"users", "orders"}


def test_left_right_full_outer_joins():
    out = pysqlast.tables(
        """
        SELECT *
        FROM a
        LEFT JOIN b ON a.id = b.id
        RIGHT JOIN c ON a.id = c.id
        FULL OUTER JOIN d ON a.id = d.id
        """
    )
    assert set(out) == {"a", "b", "c", "d"}


def test_cte_references():
    out = pysqlast.tables(
        """
        WITH recent AS (SELECT * FROM orders WHERE created_at > now())
        SELECT u.id, r.total
        FROM users u
        JOIN recent r ON r.uid = u.id
        """
    )
    # CTE name `recent` is also a relation in the outer query
    assert "users" in out
    assert "orders" in out
    assert "recent" in out


def test_subquery_in_from():
    out = pysqlast.tables(
        "SELECT t.x FROM (SELECT x FROM inner_t) t"
    )
    assert "inner_t" in out


def test_union():
    out = pysqlast.tables("SELECT * FROM a UNION ALL SELECT * FROM b")
    assert set(out) == {"a", "b"}


def test_insert_target_table():
    out = pysqlast.tables("INSERT INTO t (a, b) SELECT a, b FROM src")
    assert set(out) == {"t", "src"}


def test_update_table():
    out = pysqlast.tables("UPDATE users SET name = 'x' WHERE id = 1")
    assert out == ["users"]


def test_delete_table():
    out = pysqlast.tables("DELETE FROM users WHERE id = 1")
    assert "users" in out


def test_unique_flag_true_by_default():
    out = pysqlast.tables("SELECT * FROM t UNION ALL SELECT * FROM t")
    assert out == ["t"]


def test_unique_false_keeps_duplicates():
    out = pysqlast.tables(
        "SELECT * FROM t UNION ALL SELECT * FROM t", unique=False
    )
    assert out.count("t") >= 2


def test_dialect_postgres_quoted():
    out = pysqlast.tables('SELECT * FROM "MyTable"', dialect="postgres")
    assert out == ['"MyTable"']


def test_dialect_mysql_backticks():
    out = pysqlast.tables("SELECT * FROM `my_table`", dialect="mysql")
    assert out == ["`my_table`"]


def test_parse_error_propagates():
    with pytest.raises(ValueError):
        pysqlast.tables("NOT SQL AT ALL")
