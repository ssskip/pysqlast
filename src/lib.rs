use std::ops::ControlFlow;

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pythonize::pythonize;
use sqlparser::ast::{Expr, ObjectName, Statement, Visit, Visitor};
use sqlparser::dialect::{
    AnsiDialect, BigQueryDialect, ClickHouseDialect, DatabricksDialect, Dialect, DuckDbDialect,
    GenericDialect, HiveDialect, MsSqlDialect, MySqlDialect, PostgreSqlDialect, RedshiftSqlDialect,
    SQLiteDialect, SnowflakeDialect,
};
use sqlparser::parser::Parser;

fn pick_dialect(name: &str) -> PyResult<Box<dyn Dialect>> {
    let n = name.to_ascii_lowercase();
    let n = n.trim();
    Ok(match n {
        "generic" | "" => Box::new(GenericDialect {}),
        "ansi" | "standard" => Box::new(AnsiDialect {}),
        "postgres" | "postgresql" | "pg" => Box::new(PostgreSqlDialect {}),
        "mysql" | "my" => Box::new(MySqlDialect {}),
        "sqlite" => Box::new(SQLiteDialect {}),
        "mssql" | "sqlserver" | "ms" | "tsql" => Box::new(MsSqlDialect {}),
        "snowflake" | "sf" => Box::new(SnowflakeDialect {}),
        "bigquery" | "bq" | "gbq" => Box::new(BigQueryDialect {}),
        "redshift" | "rs" => Box::new(RedshiftSqlDialect {}),
        "hive" => Box::new(HiveDialect {}),
        "clickhouse" | "ch" => Box::new(ClickHouseDialect {}),
        "duckdb" | "duck" => Box::new(DuckDbDialect {}),
        "databricks" => Box::new(DatabricksDialect {}),
        other => {
            return Err(PyValueError::new_err(format!(
                "Unknown dialect: {other:?}. Supported: generic, ansi, postgres, mysql, sqlite, \
                 mssql, snowflake, bigquery, redshift, hive, clickhouse, duckdb, databricks"
            )));
        }
    })
}

fn parse_sql(sql: &str, dialect: &str) -> PyResult<Vec<Statement>> {
    let d = pick_dialect(dialect)?;
    Parser::parse_sql(&*d, sql).map_err(|e| PyValueError::new_err(format!("ParseError: {e}")))
}

#[pyfunction]
#[pyo3(signature = (sql, dialect = "generic"))]
fn parse<'py>(py: Python<'py>, sql: &str, dialect: &str) -> PyResult<Bound<'py, PyAny>> {
    let statements = parse_sql(sql, dialect)?;
    pythonize(py, &statements).map_err(|e| PyValueError::new_err(e.to_string()))
}

#[pyfunction]
#[pyo3(signature = (sql, dialect = "generic"))]
fn parse_one<'py>(py: Python<'py>, sql: &str, dialect: &str) -> PyResult<Bound<'py, PyAny>> {
    let mut statements = parse_sql(sql, dialect)?;
    match statements.len() {
        0 => Err(PyValueError::new_err("No statement found")),
        1 => {
            let stmt = statements.remove(0);
            pythonize(py, &stmt).map_err(|e| PyValueError::new_err(e.to_string()))
        }
        n => Err(PyValueError::new_err(format!(
            "Expected exactly 1 statement, got {n}"
        ))),
    }
}

struct TableCollector(Vec<String>);
impl Visitor for TableCollector {
    type Break = ();
    fn pre_visit_relation(&mut self, relation: &ObjectName) -> ControlFlow<()> {
        self.0.push(relation.to_string());
        ControlFlow::Continue(())
    }
}

struct ColumnCollector(Vec<String>);
impl Visitor for ColumnCollector {
    type Break = ();
    fn pre_visit_expr(&mut self, expr: &Expr) -> ControlFlow<()> {
        match expr {
            Expr::Identifier(ident) => self.0.push(ident.value.clone()),
            Expr::CompoundIdentifier(idents) => {
                let s = idents
                    .iter()
                    .map(|i| i.value.clone())
                    .collect::<Vec<_>>()
                    .join(".");
                self.0.push(s);
            }
            _ => {}
        }
        ControlFlow::Continue(())
    }
}

fn dedup_stable(mut v: Vec<String>) -> Vec<String> {
    let mut seen = std::collections::HashSet::new();
    v.retain(|s| seen.insert(s.clone()));
    v
}

#[pyfunction]
#[pyo3(signature = (sql, dialect = "generic", unique = true))]
fn tables(sql: &str, dialect: &str, unique: bool) -> PyResult<Vec<String>> {
    let statements = parse_sql(sql, dialect)?;
    let mut v = TableCollector(Vec::new());
    let _ = statements.visit(&mut v);
    Ok(if unique { dedup_stable(v.0) } else { v.0 })
}

#[pyfunction]
#[pyo3(signature = (sql, dialect = "generic", unique = true))]
fn columns(sql: &str, dialect: &str, unique: bool) -> PyResult<Vec<String>> {
    let statements = parse_sql(sql, dialect)?;
    let mut v = ColumnCollector(Vec::new());
    let _ = statements.visit(&mut v);
    Ok(if unique { dedup_stable(v.0) } else { v.0 })
}

fn statement_kind(s: &Statement) -> &'static str {
    match s {
        Statement::Query(_) => "SELECT",
        Statement::Insert(_) => "INSERT",
        Statement::Update { .. } => "UPDATE",
        Statement::Delete(_) => "DELETE",
        Statement::Merge { .. } => "MERGE",
        Statement::CreateTable(_) => "CREATE_TABLE",
        Statement::CreateView { .. } => "CREATE_VIEW",
        Statement::CreateIndex(_) => "CREATE_INDEX",
        Statement::CreateSchema { .. } => "CREATE_SCHEMA",
        Statement::CreateDatabase { .. } => "CREATE_DATABASE",
        Statement::CreateFunction { .. } => "CREATE_FUNCTION",
        Statement::AlterTable { .. } => "ALTER_TABLE",
        Statement::Drop { .. } => "DROP",
        Statement::Truncate { .. } => "TRUNCATE",
        Statement::Explain { .. } => "EXPLAIN",
        Statement::ExplainTable { .. } => "EXPLAIN_TABLE",
        Statement::ShowTables { .. } => "SHOW_TABLES",
        Statement::ShowColumns { .. } => "SHOW_COLUMNS",
        Statement::ShowVariable { .. } => "SHOW_VARIABLE",
        Statement::ShowCreate { .. } => "SHOW_CREATE",
        Statement::ShowFunctions { .. } => "SHOW_FUNCTIONS",
        Statement::Use(_) => "USE",
        Statement::StartTransaction { .. } => "BEGIN",
        Statement::Commit { .. } => "COMMIT",
        Statement::Rollback { .. } => "ROLLBACK",
        Statement::Savepoint { .. } => "SAVEPOINT",
        Statement::Grant { .. } => "GRANT",
        Statement::Revoke { .. } => "REVOKE",
        Statement::Copy { .. } => "COPY",
        Statement::Analyze { .. } => "ANALYZE",
        Statement::Comment { .. } => "COMMENT",
        _ => "OTHER",
    }
}

fn is_stmt_read_only_shallow(s: &Statement) -> bool {
    matches!(
        s,
        Statement::Query(_)
            | Statement::Explain { .. }
            | Statement::ExplainTable { .. }
            | Statement::ShowTables { .. }
            | Statement::ShowColumns { .. }
            | Statement::ShowVariable { .. }
            | Statement::ShowCreate { .. }
            | Statement::ShowFunctions { .. }
    )
}

// JSON keys produced by sqlparser's serde output that indicate a mutation
// anywhere in the tree (CTE bodies, sub-selects, etc.). These are the
// PascalCase Statement / SetExpr variant tags; sqlparser field names are
// snake_case so they don't collide.
const WRITE_KEYS: &[&str] = &[
    "Insert",
    "Update",
    "Delete",
    "Merge",
    "Truncate",
    "Copy",
    "CopyIntoSnowflake",
    "Call",
    "CreateTable",
    "CreateView",
    "CreateIndex",
    "CreateSchema",
    "CreateDatabase",
    "CreateFunction",
    "CreateProcedure",
    "CreateTrigger",
    "CreateRole",
    "CreateSequence",
    "CreateExtension",
    "CreatePolicy",
    "CreateStage",
    "CreateType",
    "AlterTable",
    "AlterView",
    "AlterIndex",
    "AlterRole",
    "AlterSchema",
    "AlterPolicy",
    "Drop",
    "DropFunction",
    "DropProcedure",
    "DropTrigger",
    "DropPolicy",
    "Grant",
    "Revoke",
];

fn json_has_no_writes(v: &serde_json::Value) -> bool {
    match v {
        serde_json::Value::Object(map) => {
            for (k, val) in map {
                if WRITE_KEYS.contains(&k.as_str()) {
                    return false;
                }
                if !json_has_no_writes(val) {
                    return false;
                }
            }
            true
        }
        serde_json::Value::Array(a) => a.iter().all(json_has_no_writes),
        _ => true,
    }
}

fn is_stmt_read_only(s: &Statement) -> bool {
    if !is_stmt_read_only_shallow(s) {
        return false;
    }
    // Top-level looks safe; confirm no nested mutation (e.g. data-modifying
    // CTEs like `WITH x AS (INSERT ... RETURNING *) SELECT * FROM x`).
    match serde_json::to_value(s) {
        Ok(v) => json_has_no_writes(&v),
        Err(_) => false,
    }
}

#[pyfunction]
#[pyo3(signature = (sql, dialect = "generic"))]
fn statement_type(sql: &str, dialect: &str) -> PyResult<Vec<String>> {
    let statements = parse_sql(sql, dialect)?;
    Ok(statements
        .iter()
        .map(|s| statement_kind(s).to_string())
        .collect())
}

#[pyfunction]
#[pyo3(signature = (sql, dialect = "generic"))]
fn is_read_only(sql: &str, dialect: &str) -> PyResult<bool> {
    let statements = parse_sql(sql, dialect)?;
    if statements.is_empty() {
        return Ok(false);
    }
    Ok(statements.iter().all(is_stmt_read_only))
}

#[pyfunction]
fn supported_dialects() -> Vec<&'static str> {
    vec![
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
}

#[pymodule]
fn _pysqlast(_py: Python, m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    m.add_function(wrap_pyfunction!(parse, m)?)?;
    m.add_function(wrap_pyfunction!(parse_one, m)?)?;
    m.add_function(wrap_pyfunction!(tables, m)?)?;
    m.add_function(wrap_pyfunction!(columns, m)?)?;
    m.add_function(wrap_pyfunction!(statement_type, m)?)?;
    m.add_function(wrap_pyfunction!(is_read_only, m)?)?;
    m.add_function(wrap_pyfunction!(supported_dialects, m)?)?;
    Ok(())
}
