"""Compatibility helper used by unchanged, previously reviewed AST/profile code.

This module contains no exporter, model loader, file operation, or hidden work.
"""


def need(condition,message):
    if not condition:
        raise ValueError(message)
