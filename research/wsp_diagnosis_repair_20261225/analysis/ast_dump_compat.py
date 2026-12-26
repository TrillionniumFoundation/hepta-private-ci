"""Canonical single-line ast.dump defaults from CPython3.13 for local3.12 audits.

Independent formatter for annotate_fields=True/include_attributes=False/
indent=None/show_empty=False. Official behavior was checked at
python/cpython v3.13.0, Lib/ast.py Gitblob d7e51aba5957062a0c2adaf9ee334a8d0bbe80a1.
No scientific function or AST node is modified.
"""
import ast


def dump313(node):
    if isinstance(node, ast.AST):
        cls = type(node)
        items = []
        for name in node._fields:
            if not hasattr(node, name):
                continue
            value = getattr(node, name)
            if value is None and getattr(cls, name, ...) is None:
                continue
            if (value is None or value == []) and not isinstance(node, (ast.Constant, ast.MatchSingleton)):
                continue
            items.append(name + "=" + dump313(value))
        return cls.__name__ + "(" + ", ".join(items) + ")"
    if isinstance(node, list):
        return "[" + ", ".join(dump313(value) for value in node) + "]"
    return repr(node)

