"""Versioned finite operation contracts; no arbitrary message transformations."""

from dataclasses import dataclass
import json

from .cell_edges import CellEdgeEnvelope, CellEdgePlan, check_value, schema_digest
from .component_types import CellError, _bounded_json, _hex, _token, digest


@dataclass(frozen=True)
class CellOperationPlan(CellEdgePlan):
    def __post_init__(self):
        if type(self.body) is not str:
            raise CellError("operation plan must contain canonical JSON")
        value = json.loads(self.body)
        if (
            type(value) is not dict
            or _bounded_json(value) != self.body
            or set(value) != {"schema", "population_digest", "cells"}
            or value["schema"] != "hepta.cell-operation-plan.v2"
        ):
            raise CellError(
                "invalid v2 operation plan schema; v1 plans are not migrated"
            )
        _hex(value["population_digest"])
        cells = value["cells"]
        if type(cells) is not dict or not 7 <= len(cells) <= 128:
            raise CellError("operation plan requires the complete bounded population")
        for cell, modes in cells.items():
            _token(cell)
            if type(modes) is not dict or not 1 <= len(modes) <= 8:
                raise CellError("Cell must have 1..8 fixed operation modes")
            for mode in modes:
                _token(mode)
        source_ports, edges = {}, 0
        for cell, modes in cells.items():
            for mode, spec in modes.items():
                if type(spec) is not dict or set(spec) != {
                    "after",
                    "external",
                    "inputs",
                    "constants",
                    "context",
                }:
                    raise CellError("invalid finite operation contract")
                after = spec["after"]
                if (
                    type(after) is not list
                    or not 1 <= len(after) <= 9
                    or len({_bounded_json(item) for item in after}) != len(after)
                    or any(
                        item is not None
                        and (type(item) is not str or item not in modes)
                        for item in after
                    )
                ):
                    raise CellError("invalid predecessor-mode set")
                occupied = set()
                for kind in ("external", "inputs", "constants", "context"):
                    fields = spec[kind]
                    if type(fields) is not dict:
                        raise CellError("operation fields must be fixed mappings")
                    for port in fields:
                        _token(port)
                        if port in occupied:
                            raise CellError("operation input categories overlap")
                        occupied.add(port)
                if len(occupied) > 32:
                    raise CellError("operation has more than 32 input ports")
                for schema in spec["external"].values():
                    schema_digest(schema)
                for constant in spec["constants"].values():
                    if type(constant) is not dict or set(constant) != {
                        "schema",
                        "value",
                    }:
                        raise CellError("constant must have a fixed schema and value")
                    schema_digest(constant["schema"])
                    check_value(constant["schema"], constant["value"])
                for context in spec["context"].values():
                    if (
                        type(context) is not dict
                        or type(context.get("kind")) is not str
                        or context["kind"] not in {"partition_digest", "request_id"}
                    ):
                        raise CellError("unknown owner context selector")
                    expected = (
                        {"kind", "cell_id"}
                        if context["kind"] == "partition_digest"
                        else {"kind"}
                    )
                    if set(context) != expected or (
                        "cell_id" in context
                        and (
                            type(context["cell_id"]) is not str
                            or context["cell_id"] not in cells
                        )
                    ):
                        raise CellError(
                            "context must bind a declared Cell in this same run"
                        )
                for route in spec["inputs"].values():
                    if type(route) is not dict or set(route) != {
                        "source_cell",
                        "source_mode",
                        "source_port",
                        "selector",
                        "schema",
                    }:
                        raise CellError("invalid operation receipt route")
                    for field in ("source_cell", "source_mode", "source_port"):
                        _token(route[field])
                    schema_digest(route["schema"])
                    source = route["source_cell"]
                    if (
                        source == cell
                        or source not in cells
                        or route["source_mode"] not in cells[source]
                    ):
                        raise CellError(
                            "operation edge requires another declared source Cell/mode"
                        )
                    path = route["selector"]
                    if (
                        type(path) is not list
                        or not 1 <= len(path) <= 8
                        or path[0] not in ("output", "partition_digest", "request_id")
                        or (path[0] != "output" and len(path) != 1)
                    ):
                        raise CellError(
                            "selector must read output or original receipt reference metadata"
                        )
                    for item in path:
                        if type(item) is str:
                            _token(item)
                        elif type(item) is not int or not 0 <= item < 2048:
                            raise CellError("invalid literal receipt selector")
                    key = (source, route["source_mode"], route["source_port"])
                    descriptor = [path, route["schema"]]
                    if key in source_ports and source_ports[key] != descriptor:
                        raise CellError(
                            "one source-mode port cannot have different schemas or selectors"
                        )
                    source_ports[key] = descriptor
                    edges += 1
            reachable = {mode for mode, spec in modes.items() if None in spec["after"]}
            for _ in modes:
                reachable |= {
                    mode
                    for mode, spec in modes.items()
                    if any(
                        previous in reachable
                        for previous in spec["after"]
                        if previous is not None
                    )
                }
            if reachable != set(modes):
                raise CellError("operation mode has no path from an initial state")
        if not 1 <= edges <= 1024 or any(
            sum(key[0] == cell for key in source_ports) > 32 for cell in cells
        ):
            raise CellError("operation routes exceed bounded edge/output-port limits")

    @property
    def graph_definition_digest(self):
        """Compare the fixed port graph, separately from population/model binding."""
        value = self.record()
        value.pop("population_digest")
        return digest(value)


@dataclass(frozen=True)
class CellOperationEnvelope(CellEdgeEnvelope):
    def __post_init__(self):
        if type(self.body) is not str:
            raise CellError("operation envelope must contain canonical JSON")
        value = json.loads(self.body)
        if (
            type(value) is not dict
            or _bounded_json(value) != self.body
            or value.get("schema") != "hepta.cell-edge-envelope.v2"
        ):
            raise CellError("invalid v2 operation envelope")
