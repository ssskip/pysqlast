"""Tests for pysqlast.statement_type()."""
import pytest

import pysqlast


@pytest.mark.parametrize(
    "sql,expected",
    [
        ("SELECT 1", "SELECT"),
        ("(SELECT 1)", "SELECT"),
        ("WITH x AS (SELECT 1) SELECT * FROM x", "SELECT"),
        ("INSERT INTO t VALUES (1)", "INSERT"),
        ("UPDATE t SET x=1", "UPDATE"),
        ("DELETE FROM t", "DELETE"),
        ("CREATE TABLE t (id INT)", "CREATE_TABLE"),
        ("CREATE VIEW v AS SELECT 1", "CREATE_VIEW"),
        ("CREATE INDEX i ON t (a)", "CREATE_INDEX"),
        ("CREATE SCHEMA s", "CREATE_SCHEMA"),
        ("DROP TABLE t", "DROP"),
        ("TRUNCATE TABLE t", "TRUNCATE"),
        ("ALTER TABLE t ADD COLUMN x INT", "ALTER_TABLE"),
        ("EXPLAIN SELECT 1", "EXPLAIN"),
        ("BEGIN", "BEGIN"),
        ("COMMIT", "COMMIT"),
        ("ROLLBACK", "ROLLBACK"),
    ],
)
def test_single_statement_kind(sql, expected):
    assert pysqlast.statement_type(sql) == [expected]


def test_multi_statement_kinds_in_order():
    out = pysqlast.statement_type(
        "SELECT 1; INSERT INTO t VALUES (1); UPDATE t SET x=1; DELETE FROM t"
    )
    assert out == ["SELECT", "INSERT", "UPDATE", "DELETE"]


def test_empty_returns_empty_list():
    assert pysqlast.statement_type("") == []


def test_dialect_specific_grant():
    # GRANT exists in most dialects; just check it doesn't crash and returns
    # exactly one kind.
    out = pysqlast.statement_type(
        "GRANT SELECT ON t TO alice", dialect="postgres"
    )
    assert len(out) == 1


def test_parse_error_propagates():
    with pytest.raises(ValueError):
        pysqlast.statement_type("definitely not sql")
