"""Tests for dialect selection and aliasing."""
import pytest

import pysqlast

ALL_DIALECTS = [
    "generic",
    "ansi",
    "postgres",
    "mysql",
    "sqlite",
    "mssql",
    "snowflake",
    "bigquery",
    "redshift",
    "hive",
    "clickhouse",
    "duckdb",
    "databricks",
]


def test_supported_dialects_is_stable():
    out = pysqlast.supported_dialects()
    assert set(out) == set(ALL_DIALECTS)


@pytest.mark.parametrize("d", ALL_DIALECTS)
def test_every_dialect_parses_basic_select(d):
    out = pysqlast.parse_one("SELECT 1", dialect=d)
    assert isinstance(out, dict)


@pytest.mark.parametrize(
    "alias,canonical_kw",
    [
        ("pg", "Query"),
        ("psql", "Query"),  # not aliased — should fail
        ("postgresql", "Query"),
        ("my", "Query"),
        ("sqlserver", "Query"),
        ("tsql", "Query"),
        ("ms", "Query"),
        ("bq", "Query"),
        ("gbq", "Query"),
        ("sf", "Query"),
        ("ch", "Query"),
        ("duck", "Query"),
        ("rs", "Query"),
    ],
)
def test_dialect_aliases(alias, canonical_kw):
    if alias == "psql":
        # psql is NOT an alias we ship; document the contract
        with pytest.raises(ValueError, match="Unknown dialect"):
            pysqlast.parse_one("SELECT 1", dialect=alias)
        return
    out = pysqlast.parse_one("SELECT 1", dialect=alias)
    assert canonical_kw in out


def test_dialect_case_insensitive():
    a = pysqlast.parse_one("SELECT 1", dialect="POSTGRES")
    b = pysqlast.parse_one("SELECT 1", dialect="postgres")
    assert a == b


def test_dialect_with_surrounding_whitespace():
    out = pysqlast.parse_one("SELECT 1", dialect="  postgres  ")
    assert "Query" in out


def test_unknown_dialect_lists_supported():
    with pytest.raises(ValueError, match="Supported:"):
        pysqlast.parse_one("SELECT 1", dialect="oracle12c")


def test_mysql_specific_backtick_identifiers():
    # MySQL accepts backticked identifiers — Postgres does not.
    pysqlast.parse_one("SELECT `id` FROM `t`", dialect="mysql")
    with pytest.raises(ValueError):
        pysqlast.parse_one("SELECT `id` FROM `t`", dialect="postgres")


def test_postgres_specific_double_colon_cast():
    out = pysqlast.parse_one("SELECT '1'::int", dialect="postgres")
    assert isinstance(out, dict)


def test_bigquery_three_part_table():
    out = pysqlast.tables(
        "SELECT * FROM `proj.dataset.tbl`", dialect="bigquery"
    )
    assert out  # at least one entry, parses cleanly
