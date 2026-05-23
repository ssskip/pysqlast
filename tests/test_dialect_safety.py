"""Cross-dialect safety regression tests for `is_read_only`.

The read-only guard uses a strict **deny-by-default** allowlist on the
top-level statement (Query, Explain, ExplainTable, Show*). Anything
else — including dialect-specific data-movement statements
(Redshift UNLOAD/COPY/VACUUM, Snowflake COPY INTO, MySQL LOAD DATA,
MSSQL BACKUP, etc.), session-state mutations (SET, BEGIN, USE),
prepared-statement plumbing (PREPARE/EXECUTE/DEALLOCATE), and
extension/attach commands (DuckDB INSTALL/ATTACH, Postgres LISTEN/NOTIFY) —
must NOT be classified as read-only, regardless of whether sqlparser
gives it its own Statement variant or surfaces it as a parse error.

If sqlparser upgrades introduce a new Statement variant for any of
these, the deny-by-default allowlist still catches them. These tests
exist to prove that contract holds, and to flag the day it stops
holding so we can react explicitly.
"""
import pytest

import pysqlast


def _is_refused(sql: str, dialect: str) -> bool:
    """An MCP guard refuses the SQL iff is_read_only is False *or* parsing
    fails — both outcomes mean "we cannot statically prove this is safe."
    """
    try:
        return pysqlast.is_read_only(sql, dialect=dialect) is False
    except ValueError:
        return True


@pytest.mark.parametrize(
    "dialect,sql",
    [
        # Redshift data movement / maintenance — must never be read-only.
        ("redshift", "UNLOAD ('select * from t') TO 's3://b/p' IAM_ROLE 'arn'"),
        ("redshift", "COPY t FROM 's3://b/p' IAM_ROLE 'arn'"),
        ("redshift", "VACUUM FULL t"),
        ("redshift", "ANALYZE t"),
        # Snowflake bulk loaders / stage ops.
        ("snowflake", "COPY INTO t FROM @stage"),
        ("snowflake", "PUT file:///tmp/x.csv @stage"),
        ("snowflake", "REMOVE @stage/file.csv"),
        # MySQL bulk loader.
        ("mysql", "LOAD DATA INFILE '/tmp/x.csv' INTO TABLE t"),
        ("mysql", "FLUSH TABLES"),
        # MSSQL backup/restore.
        ("mssql", "BACKUP DATABASE db TO DISK = '/tmp/x.bak'"),
        ("mssql", "RESTORE DATABASE db FROM DISK = '/tmp/x.bak'"),
        # Postgres maintenance & pub/sub & prepared-statement plumbing.
        ("postgres", "LISTEN ch"),
        ("postgres", "NOTIFY ch"),
        ("postgres", "UNLISTEN ch"),
        ("postgres", "REINDEX TABLE t"),
        ("postgres", "CLUSTER t"),
        ("postgres", "LOCK TABLE t"),
        ("postgres", "PREPARE p AS SELECT 1"),
        ("postgres", "EXECUTE p"),
        ("postgres", "DEALLOCATE p"),
        # DuckDB attach/install — side effects on the runtime.
        ("duckdb", "ATTACH 'x.db' AS x"),
        ("duckdb", "DETACH x"),
        ("duckdb", "INSTALL httpfs"),
        ("duckdb", "LOAD httpfs"),
        # ClickHouse maintenance.
        ("clickhouse", "OPTIMIZE TABLE t"),
        # Generic / cross-dialect mutations.
        ("generic", "CALL my_proc(1, 2)"),
        ("generic", "SET search_path = public"),
        ("generic", "SET ROLE admin"),
        ("generic", "BEGIN"),
        ("generic", "COMMIT"),
        ("generic", "ROLLBACK"),
        ("generic", "USE other_db"),
    ],
)
def test_dialect_specific_mutations_refused(dialect, sql):
    assert _is_refused(sql, dialect), (
        f"is_read_only must refuse {dialect!r}: {sql!r} "
        f"(parses cleanly AND returns True — security regression)"
    )


# Data-modifying CTEs — the SetExpr::{Insert,Update,Delete} case that
# the nested WRITE_KEYS scan exists to catch. Top-level is a Query, so
# the shallow allowlist alone would let it through.
@pytest.mark.parametrize(
    "sql",
    [
        "WITH x AS (INSERT INTO t VALUES (1) RETURNING *) SELECT * FROM x",
        "WITH x AS (UPDATE t SET a = 1 RETURNING *) SELECT * FROM x",
        "WITH x AS (DELETE FROM t RETURNING *) SELECT * FROM x",
        # Mixed: read CTE alongside a write CTE — still must be refused.
        """
        WITH
          reads AS (SELECT * FROM other),
          writes AS (DELETE FROM t WHERE id IN (SELECT id FROM reads) RETURNING *)
        SELECT * FROM writes
        """,
    ],
)
def test_data_modifying_cte_refused(sql):
    assert _is_refused(sql, "postgres"), sql


# Belt-and-suspenders: confirm the read-only allowlist actually accepts
# the things it claims to.
@pytest.mark.parametrize(
    "dialect,sql",
    [
        ("postgres", "SELECT 1"),
        ("postgres", "SELECT * FROM t WHERE a = 1"),
        ("postgres", "EXPLAIN SELECT 1"),
        ("postgres", "EXPLAIN ANALYZE SELECT 1"),
        ("postgres", "WITH x AS (SELECT 1) SELECT * FROM x"),
        ("mysql", "SHOW TABLES"),
        ("mysql", "SHOW COLUMNS FROM t"),
        ("generic", "(SELECT 1) UNION ALL (SELECT 2)"),
    ],
)
def test_safe_statements_accepted(dialect, sql):
    assert pysqlast.is_read_only(sql, dialect=dialect) is True, sql


# Sanity: if a future sqlparser bump renames or splits a Statement
# variant we listed in `statement_kind`, that statement should still be
# refused by `is_read_only` because the shallow allowlist is positive
# (allow these) rather than negative (deny these). This test pins that.
def test_unknown_statement_kind_still_refused():
    # CREATE FUNCTION exists in Postgres — at minimum it must be refused
    # even if `statement_kind` returns 'OTHER' on a future version.
    sql = (
        "CREATE FUNCTION add1(x INT) RETURNS INT "
        "LANGUAGE SQL AS $$ SELECT x + 1 $$"
    )
    try:
        kind = pysqlast.statement_type(sql, dialect="postgres")
    except ValueError:
        # If it stops parsing, that's also refusal — fine.
        return
    # Whether kind is 'CREATE_FUNCTION' or 'OTHER', is_read_only must say No.
    assert pysqlast.is_read_only(sql, dialect="postgres") is False, kind
