"""Bind actual package refusals to retained source bytes and parser locations.

Only the existing graph's checked structural origin selects a module. Names
inside error messages are never interpreted. These diagnostics grant neither
Core admission nor authority to run a generated artifact.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import re

from .hia_diagnostics import bind_assembly_diagnostic, program_diagnostic
from .hia_module_interface import WORKSPACE_SCHEMA
from .hia_program import HIAProgramRejected

ORIGIN_SCHEMA = "hepta.hia.module-package-source-origin.v1"
_CORE_PATH = re.compile(r"/functions/(0|[1-9][0-9]*)(?:/blocks/(0|[1-9][0-9]*)(?:/(ops/(0|[1-9][0-9]*)|term))?)?\Z")
_BOUND_ATTRIBUTES = ("source_name", "source_sha256", "source_bytes", "line", "column",
                     "source_span", "related_locations")


def _identity(source):
    return {"path": source["path"], "format": source["format"],
            "sha256": sha256(source["raw"]).hexdigest(), "bytes": len(source["raw"])}


def _origin(package, source, index, core_path=None):
    return {"schema": ORIGIN_SCHEMA, "package": deepcopy(package), "module_index": index,
            "source": _identity(source), "core_path": core_path, "mapping_grants_admission": False}


def _bind_identity(error, source):
    error.source_name = source["path"]
    error.source_sha256 = sha256(source["raw"]).hexdigest()
    error.source_bytes = len(source["raw"])


def bind_package_parse_refusal(error, source, *, package, module_index):
    """Name the very bytes which the ordinary parser just refused."""
    _bind_identity(error, source)
    if isinstance(error, HIAProgramRejected) and source["format"] in {"hia-asm.v1", "hia-asm.v2"}:
        bind_assembly_diagnostic(error, source["raw"], source["path"], locations=source["locations"])
    error.package_origin = _origin(package, source, module_index)


def _original_context(error, sources, workspace):
    """Validate the graph's original indexes against the captured module tree."""
    context = error.location
    if type(context) is not dict:
        return None
    origin = context.get("workspace_origin")
    if type(origin) is not dict or origin.get("mapping_grants_admission") is not False:
        return None
    inputs = origin.get("inputs")
    expected_input = {"schema": WORKSPACE_SCHEMA, "sha256": sha256(workspace).hexdigest(), "bytes": len(workspace)}
    if type(inputs) is not list or not inputs or inputs[0] != expected_input:
        return None
    index, function_index = origin.get("module_index"), origin.get("function_index")
    if type(index) is not int or not 0 <= index < len(sources) or type(function_index) is not int:
        return None
    source = sources[index]
    core = source["core"]
    functions = core.get("functions")
    if (type(functions) is not list or not 0 <= function_index < len(functions)
            or core.get("module") != origin.get("module")):
        return None
    function = functions[function_index]
    if type(function) is not dict or function.get("name") != origin.get("function"):
        return None
    if "function_index" in context:
        preceding = [row["core"].get("functions") for row in sources[:index]]
        if (any(type(rows) is not list for rows in preceding)
                or type(context["function_index"]) is not int
                or context["function_index"] != sum(map(len, preceding)) + function_index):
            return None
    prefix = "/modules/" + str(index) + "/core"
    path = origin.get("path")
    if type(path) is not str or not path.startswith(prefix + "/"):
        return None
    local_path = path[len(prefix):]
    if len(local_path) > 256:
        return None
    match = _CORE_PATH.fullmatch(local_path)
    if match is None or int(match[1]) != function_index:
        return None
    kind = "function"
    if match[2] is not None:
        blocks = function.get("blocks")
        block_index = int(match[2])
        if type(blocks) is not list or not 0 <= block_index < len(blocks):
            return None
        block = blocks[block_index]
        if type(block) is not dict or block.get("id") != context.get("block"):
            return None
        if "block_index" in context and (type(context["block_index"]) is not int
                                          or context["block_index"] != block_index):
            return None
        kind = "block"
        if match[3] == "term":
            if "term" not in block or context.get("kind") != "terminator":
                return None
            kind = "terminator"
        elif match[4] is not None:
            operations, operation = block.get("ops"), int(match[4])
            if (type(operations) is not list or not 0 <= operation < len(operations)
                    or context.get("kind") != "instruction" or type(context.get("operation")) is not int
                    or context["operation"] != operation):
                return None
            kind = "instruction"
    if origin.get("kind") != kind:
        return None
    # The graph may retain only a function/block origin when a later checker
    # coordinate is unavailable. Do not turn that into a guessed instruction.
    if context.get("kind") in {"instruction", "terminator"} and context["kind"] != kind:
        return None
    if context.get("kind") == "duplicate_function":
        return None  # The native graph rejects these before linked Core exists.
    local_context = {key: deepcopy(value) for key, value in context.items()
                     if key not in {"workspace_origin", "package_origin"}}
    local_context.update(function=function["name"], function_index=function_index)
    return index, source, local_path, local_context


def bind_package_core_refusal(error, sources, workspace, *, package):
    """Join one genuine graph/Core refusal to that invocation's source capture."""
    if not isinstance(error, HIAProgramRejected):
        return
    selected = _original_context(error, sources, workspace)
    if selected is None:
        return
    index, source, local_path, local_context = selected
    _bind_identity(error, source)
    if source["format"] in {"hia-asm.v1", "hia-asm.v2"}:
        located = HIAProgramRejected("original package source context", error.code,
                                     location=local_context, related_values=error.related_values)
        bind_assembly_diagnostic(located, source["raw"], source["path"], locations=source["locations"])
        span = getattr(located, "source_span", None)
        # Main and related spans must remain inside the graph-selected source
        # structure. The original linked context on error itself is untouched.
        valid_span = type(span) is dict and (span.get("path") == local_path
                         or type(span.get("path")) is str and span["path"].startswith(local_path + "/"))
        function_prefix = "/functions/" + str(local_context["function_index"]) + "/"
        if valid_span and all(type(row.get("path")) is str and row["path"].startswith(function_prefix)
                              for row in located.related_locations):
            for attribute in _BOUND_ATTRIBUTES:
                setattr(error, attribute, deepcopy(getattr(located, attribute)))
    origin = _origin(package, source, index, local_path)
    error.package_origin = origin
    error.location = {**error.location, "package_origin": deepcopy(origin)}


def package_diagnostic(error):
    """Serialize original language diagnostics or a source decoder's identity."""
    if isinstance(error, HIAProgramRejected):
        result = program_diagnostic(error)
    elif hasattr(error, "package_origin"):
        # JSON syntax/framing has no parser-span protocol in this adapter.
        result = {"code": getattr(error, "code", "E_HIA_MODULE_PACKAGE_SOURCE"),
                  "message": str(error), "phase": "source_input",
                  "source_name": error.source_name, "source_sha256": error.source_sha256,
                  "source_bytes": error.source_bytes, "line": None, "column": None,
                  "span": None, "related": [], "core_location": None}
    else:
        return None
    if hasattr(error, "package_origin"):
        result["package_origin"] = deepcopy(error.package_origin)
    return result
