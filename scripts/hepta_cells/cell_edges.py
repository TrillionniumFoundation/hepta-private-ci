"""Bounded data contracts for owner-mediated experimental Cell messages.

Port schemas describe JSON shape, not truth, authority or a native Circuit ABI.
Only literal receipt-output paths are supported; there is no host transform port.
"""

from dataclasses import dataclass
import json

from .component_types import CellError, _bounded_json, _hex, _token, digest


def check_value(schema, value):
    _bounded_json(value, 65536)
    number = lambda item: type(item) in (int, float)
    vector = lambda item: (
        type(item) is list and 1 <= len(item) <= 2048 and all(map(number, item))
    )
    valid = {
        "json": lambda: True,
        "number": lambda: number(value),
        "vector": lambda: vector(value),
        "matrix": lambda: (
            type(value) is list
            and 1 <= len(value) <= 2048
            and all(map(vector, value))
            and len({len(row) for row in value}) == 1
        ),
    }
    if schema not in valid or not valid[schema]():
        raise CellError("edge port JSON does not match its fixed schema")


def schema_digest(schema):
    if type(schema) is not str or schema not in {"json", "number", "vector", "matrix"}:
        raise CellError("unknown bounded edge port schema")
    return digest(["hepta.cell-edge-schema.v1", schema, 65536, 2048])


@dataclass(frozen=True)
class CellEdgePlan:
    """Canonical plan: all Cell IDs, external inputs and explicit internal edges."""

    body: str

    def __post_init__(self):
        if type(self.body) is not str:
            raise CellError("edge plan must be canonical JSON")
        value = json.loads(self.body)
        if (
            _bounded_json(value) != self.body
            or type(value) is not dict
            or set(value) != {"schema", "population_digest", "external_ports", "edges"}
            or value["schema"] != "hepta.cell-edge-plan.v1"
        ):
            raise CellError("invalid edge plan schema")
        _hex(value["population_digest"])
        ports, edges = value["external_ports"], value["edges"]
        if (
            type(ports) is not dict
            or not 7 <= len(ports) <= 128
            or type(edges) is not list
            or not 1 <= len(edges) <= 1024
        ):
            raise CellError("edge plan exceeds population or route bounds")
        occupied, counts, source_ports, ids = set(), {}, {}, []
        for cell, external in ports.items():
            _token(cell)
            if type(external) is not dict or len(external) > 32:
                raise CellError("invalid external port mapping")
            counts[cell] = len(external)
            for name, schema in external.items():
                _token(name)
                schema_digest(schema)
                occupied.add((cell, name))
        for edge in edges:
            if type(edge) is not dict or set(edge) != {
                "id",
                "source_cell",
                "source_port",
                "selector",
                "target_cell",
                "target_port",
                "schema",
            }:
                raise CellError("invalid internal edge shape")
            for key in (
                "id",
                "source_cell",
                "source_port",
                "target_cell",
                "target_port",
            ):
                _token(edge[key])
            schema_digest(edge["schema"])
            if (
                edge["source_cell"] not in ports
                or edge["target_cell"] not in ports
                or edge["source_cell"] == edge["target_cell"]
            ):
                raise CellError("edge must connect two declared Cells")
            path = edge["selector"]
            if type(path) is not list or not 1 <= len(path) <= 8:
                raise CellError("invalid bounded output selector")
            for part in path:
                if type(part) is str:
                    _token(part)
                elif type(part) is not int or not 0 <= part < 2048:
                    raise CellError("selector requires literal keys or bounded indices")
            target = (edge["target_cell"], edge["target_port"])
            if target in occupied:
                raise CellError("duplicate or external/internal overlapping input")
            occupied.add(target)
            counts[edge["target_cell"]] += 1
            source = (edge["source_cell"], edge["source_port"])
            descriptor = [path, edge["schema"]]
            if source in source_ports and source_ports[source] != descriptor:
                raise CellError(
                    "one output port cannot have different selectors or schemas"
                )
            source_ports[source] = descriptor
            ids.append(edge["id"])
        if (
            ids != sorted(set(ids))
            or any(count > 32 for count in counts.values())
            or any(
                sum(source[0] == cell for source in source_ports) > 32 for cell in ports
            )
        ):
            raise CellError("edges must have sorted unique IDs and bounded input ports")

    @classmethod
    def from_record(cls, record):
        return cls(_bounded_json(record))

    def record(self):
        return json.loads(self.body)

    @property
    def digest(self):
        return digest(self.record())


@dataclass(frozen=True)
class CellEdgeEnvelope:
    """Untrusted transport copy; acceptance always reconstructs owner evidence."""

    body: str

    def __post_init__(self):
        if type(self.body) is not str:
            raise CellError("edge envelope must be canonical JSON")
        value = json.loads(self.body)
        if (
            _bounded_json(value) != self.body
            or type(value) is not dict
            or value.get("schema") != "hepta.cell-edge-envelope.v1"
        ):
            raise CellError("invalid edge envelope")

    @classmethod
    def from_record(cls, record):
        return cls(_bounded_json(record))

    def record(self):
        return json.loads(self.body)

    @property
    def digest(self):
        return digest(self.record())


def selected_output(output, path, schema):
    value = output
    for key in path:
        if type(key) is str and type(value) is dict and key in value:
            value = value[key]
        elif type(key) is int and type(value) is list and key < len(value):
            value = value[key]
        else:
            raise CellError("source receipt is missing its declared output port")
    check_value(schema, value)
    return json.loads(_bounded_json(value))
