"""Smoke tests for the module surface itself."""
import re

import pysqlast


def test_version_present_and_semverish():
    assert isinstance(pysqlast.__version__, str)
    assert re.match(r"^\d+\.\d+\.\d+", pysqlast.__version__)


def test_public_api_exports():
    expected = {
        "parse",
        "parse_one",
        "tables",
        "columns",
        "statement_type",
        "is_read_only",
        "supported_dialects",
        "walk",
        "find",
        "find_all",
        "SqlParseError",
        "__version__",
    }
    assert expected <= set(pysqlast.__all__) | {"__version__"}
    for name in expected:
        assert hasattr(pysqlast, name), name


def test_sqlparseerror_is_valueerror():
    # Users can `except pysqlast.SqlParseError` and catch parse failures.
    assert issubclass(pysqlast.SqlParseError, ValueError)
    try:
        pysqlast.parse("NOT SQL")
    except pysqlast.SqlParseError:
        pass
    else:
        raise AssertionError("expected SqlParseError")
