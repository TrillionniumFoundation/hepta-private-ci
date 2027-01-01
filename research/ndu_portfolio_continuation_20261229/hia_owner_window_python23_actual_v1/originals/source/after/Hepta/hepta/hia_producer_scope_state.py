"""Canonical producer ContextVars shared by scopes and Core custody checks.

Each variable is constructed exactly once in this module. The existing
producer modules alias these same objects and retain their original get/set,
token reset and nested-scope behavior. Reading state performs no import of a
producer, manifest, native image or build pipeline.
"""
from contextvars import ContextVar

COMPILER_PRODUCER = ContextVar("hia_operator_compiler_producer", default=None)
HOSTED_SCALAR_PRODUCER = ContextVar("hia_operator_hosted_scalar_object_producer", default=None)
MODULE_CORE_JSON_OWNER = ContextVar("hia_module_core_json_private_owner", default=None)
MODULE_CORE_JSON_INTAKE = ContextVar("hia_module_core_json_raw_intake", default=None)
