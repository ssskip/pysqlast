"""Tests for pysqlast.is_read_only() — the MCP guard helper."""
import pytest

import pysqlast


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "SELECT * FROM users WHERE id = 1",
        "WITH x AS (SELECT 1) SELECT * FROM x",
        "EXPLAIN SELECT 1",
        "EXPLAIN ANALYZE SELECT 1",
        "SHOW TABLES",
        "SHOW COLUMNS FROM t",
        "(SELECT 1) UNION ALL (SELECT 2)",
    ],
)
def test_read_only_true(sql):
    assert pysqlast.is_read_only(sql) is True, sql


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO t VALUES (1)",
        "INSERT INTO t SELECT * FROM s",
        "UPDATE t SET x = 1 WHERE id = 2",
        "DELETE FROM t",
        "TRUNCATE TABLE t",
        "DROP TABLE t",
        "CREATE TABLE t (id INT)",
        "CREATE VIEW v AS SELECT 1",
        "ALTER TABLE t ADD COLUMN x INT",
        "GRANT SELECT ON t TO alice",
        "REVOKE SELECT ON t FROM alice",
        "BEGIN",
        "COMMIT",
        "ROLLBACK",
        # CTE that performs an INSERT must not be considered read-only
        "WITH ins AS (INSERT INTO t VALUES (1) RETURNING *) SELECT * FROM ins",
    ],
)
def test_read_only_false(sql):
    assert pysqlast.is_read_only(sql, dialect="postgres") is False, sql


def test_multi_statement_all_read_only():
    assert pysqlast.is_read_only("SELECT 1; SELECT 2") is True


def test_multi_statement_one_write_taints_all():
    assert pysqlast.is_read_only("SELECT 1; UPDATE t SET x = 1") is False
    assert pysqlast.is_read_only("UPDATE t SET x = 1; SELECT 1") is False


def test_empty_input_is_not_read_only():
    # Empty SQL has no statements — refuse rather than silently allow.
    assert pysqlast.is_read_only("") is False


def test_parse_error_propagates():
    with pytest.raises(ValueError):
        pysqlast.is_read_only("NOT SQL")
