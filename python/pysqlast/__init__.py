"""pysqlast — fast, friendly Python SQL AST powered by sqlparser-rs.

Quick start
-----------

    >>> import pysqlast
    >>> pysqlast.tables("select u.id from users u join orders o on o.uid=u.id")
    ['users', 'orders']
    >>> pysqlast.is_read_only("update t set x=1")
    False

The :func:`parse` and :func:`parse_one` functions return plain Python
dictionaries/lists that mirror the ``sqlparser`` Rust AST (serde JSON
representation). That keeps the surface area small and lets you traverse
with familiar Python idioms.
"""
from __future__ import annotations

from typing import Callable, Iterator, List, Optional, Union

from ._pysqlast import (  # type: ignore[attr-defined]
    __version__,
    columns,
    is_read_only,
    parse,
    parse_one,
    statement_type,
    supported_dialects,
    tables,
)

Node = Union[dict, list, str, int, float, bool, None]

__all__ = [
    "__version__",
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
]


# `parse` raises ValueError from Rust; alias for clarity in user code.
SqlParseError = ValueError


def walk(node: Node) -> Iterator[Node]:
    """Yield every node (dict/list/scalar) in the AST in depth-first order.

    Works on the output of :func:`parse` / :func:`parse_one`.
    """
    yield node
    if isinstance(node, dict):
        for v in node.values():
            yield from walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v)


def find(node: Node, predicate: Callable[[Node], bool]) -> Optional[Node]:
    """Return the first node matching ``predicate``, or ``None``."""
    for n in walk(node):
        if predicate(n):
            return n
    return None


def find_all(node: Node, predicate: Callable[[Node], bool]) -> List[Node]:
    """Return every node matching ``predicate``."""
    return [n for n in walk(node) if predicate(n)]
