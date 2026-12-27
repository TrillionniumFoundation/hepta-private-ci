"""A finite, data-only F64 array DAG with explicit F32 output rounding.

This is a research interpreter, not HIA, a Python sandbox, or a model editor.
Program input is JSON data; no Python expressions, imports, callbacks, paths,
network operations, loops, or optimizer operations are in the language.
The external once-run driver supplies process limits. In-process time/RSS
checks are cooperative and cannot interrupt an in-progress BLAS/LAPACK call.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import re
import resource
import time

import numpy as np


PROGRAM_SCHEMA = "wsp-typed-array-dag-v1"
CAPSULE_SCHEMA = "wsp-typed-array-capsule-v1"
PROGRAM_BYTES_MAX = 16_384
MANIFEST_BYTES_MAX = 65_536
CAPSULE_BYTES_MAX = 8 * 1024 * 1024
ARRAY_STORAGE_BYTES_MAX = 32 * 1024 * 1024
NODES_MAX = 128
ARRAYS_MAX = 80
SCALAR_LITERALS_MAX = 64
DIMENSION_MAX = 4096
MATMUL_TERMS_MAX = 64_000_000
SOLVE_DIMENSION_MAX = 32
CPU_SECONDS_MAX = 30.0
WALL_SECONDS_MAX = 60.0
RSS_BYTES_MAX = 1024 * 1024 * 1024
OUTPUT_LABELS = ("gate", "up", "down")
OUTPUT_LENGTH = 896
IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
DTYPES = {"f32le": ("<f4", 4), "f64le": ("<f8", 8)}


class Rejected(ValueError):
    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail = code, detail


class EvaluationFailure(Rejected):
    def __init__(self, code, detail, trace, costs):
        super().__init__(code, detail)
        self.trace, self.costs = tuple(trace), costs


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def require(condition, code, detail):
    if not condition:
        raise Rejected(code, detail)


def _object(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "DUPLICATE_KEY", str(key))
        value[key] = item
    return value


def strict_json(raw: bytes, byte_limit: int):
    require(type(raw) is bytes, "INPUT_TYPE", "immutable bytes required")
    require(0 < len(raw) <= byte_limit, "JSON_BYTE_LIMIT", str(len(raw)))

    def bad_constant(value):
        raise Rejected("NONFINITE_LITERAL", value)

    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_object,
                           parse_constant=bad_constant)
    except Rejected:
        raise
    except (UnicodeError, ValueError, RecursionError) as error:
        raise Rejected("JSON_INVALID", str(error)[:160]) from error

    def bounded(item, depth=0):
        require(depth <= 12, "JSON_DEPTH", str(depth))
        if type(item) is float:
            require(math.isfinite(item), "NONFINITE_LITERAL", repr(item))
        elif type(item) is dict:
            for child in item.values():
                bounded(child, depth + 1)
        elif type(item) is list:
            for child in item:
                bounded(child, depth + 1)
    bounded(value)
    return value


def keys(value, expected, scope):
    require(type(value) is dict and set(value) == set(expected),
            "SCHEMA_KEYS", scope)


def integer(value, lower, upper, scope):
    require(type(value) is int and lower <= value <= upper,
            "INTEGER_RANGE", scope)
    return value


def number(value):
    require(type(value) in (int, float), "SCALAR_TYPE", repr(value)[:80])
    try:
        result = float(value)
    except (OverflowError, ValueError) as error:
        raise Rejected("SCALAR_RANGE", repr(value)[:80]) from error
    require(math.isfinite(result), "NONFINITE_LITERAL", repr(value)[:80])
    return result


def name(value, scope):
    require(type(value) is str and IDENTIFIER.fullmatch(value) is not None,
            "IDENTIFIER", scope)
    return value


def elements(shape):
    return math.prod(shape)


def shape_check(shape):
    require(len(shape) <= 2 and all(type(d) is int and 1 <= d <= DIMENSION_MAX
                                  for d in shape), "SHAPE_RANGE", str(shape))
    return tuple(shape)


def broadcast(left, right):
    rank = max(len(left), len(right))
    a = (1,) * (rank - len(left)) + left
    b = (1,) * (rank - len(right)) + right
    require(all(x == y or x == 1 or y == 1 for x, y in zip(a, b)),
            "BROADCAST_SHAPE", str((left, right)))
    return tuple(max(x, y) for x, y in zip(a, b))


@dataclass(frozen=True)
class ArraySpec:
    name: str
    shape: tuple[int, ...]
    dtype: str
    role: str
    bytes: int
    sha256: str


@dataclass(frozen=True)
class Node:
    id: str
    op: str
    args: tuple[str | float, ...]
    attrs_json: bytes
    shape: tuple[int, ...]
    dependencies: tuple[str, ...]
    matmul_terms: int
    solve_work_units: int
    workspace_bytes: int


@dataclass(frozen=True)
class Admission:
    program_bytes: bytes
    capsule_manifest_bytes: bytes
    program_sha256: str
    canonical_program_sha256: str
    capsule_manifest_sha256: str
    arrays: tuple[ArraySpec, ...]
    nodes: tuple[Node, ...]
    outputs: tuple[str, ...]
    scalar_literals: int
    matmul_terms: int
    solve_work_units: int
    elementwise_output_elements: int
    raw_input_bytes: int
    retained_f64_bytes: int
    peak_workspace_bytes: int
    logical_array_bytes_bound: int

    def report(self):
        return {
            "schema": "wsp-dag-admission-v1",
            "program_sha256": self.program_sha256,
            "canonical_program_sha256": self.canonical_program_sha256,
            "capsule_manifest_sha256": self.capsule_manifest_sha256,
            "nodes": len(self.nodes), "scalar_literals": self.scalar_literals,
            "matmul_scalar_product_terms": self.matmul_terms,
            "solve_work_units_proxy": self.solve_work_units,
            "elementwise_output_elements_proxy": self.elementwise_output_elements,
            "raw_input_bytes": self.raw_input_bytes,
            "retained_f64_bytes": self.retained_f64_bytes,
            "peak_numpy_array_workspace_bytes": self.peak_workspace_bytes,
            "logical_array_bytes_bound": self.logical_array_bytes_bound,
            "storage_scope": "raw numeric bytes, all declared F64 input copies, "
                "retained non-input outputs and conservative explicit NumPy array "
                "workspace; not a proof of BLAS allocator or Python RSS usage",
            "outputs": {label: {"node": node_id, "shape": [OUTPUT_LENGTH]}
                        for label, node_id in zip(OUTPUT_LABELS, self.outputs)},
            "dependencies": {n.id: list(n.dependencies) for n in self.nodes
                             if n.id in self.outputs},
            "dependency_scope": "syntactic ancestry, not non-cancellation or "
                                "causal-use proof",
        }


def admit(program_bytes: bytes, capsule_manifest_bytes: bytes) -> Admission:
    """Validate the entire immutable graph and its storage/work costs first."""
    program = strict_json(program_bytes, PROGRAM_BYTES_MAX)
    manifest = strict_json(capsule_manifest_bytes, MANIFEST_BYTES_MAX)
    keys(program, ("schema", "nodes", "outputs"), "program")
    require(program["schema"] == PROGRAM_SCHEMA, "PROGRAM_SCHEMA", "version")
    keys(manifest, ("schema", "bindings", "arrays"), "capsule")
    require(manifest["schema"] == CAPSULE_SCHEMA, "CAPSULE_SCHEMA", "version")
    require(type(manifest["bindings"]) is dict, "BINDINGS_TYPE", "object required")
    require(type(manifest["arrays"]) is list and
            1 <= len(manifest["arrays"]) <= ARRAYS_MAX, "ARRAY_COUNT", "capsule")
    specs = {}
    raw_bytes = retained_bytes = 0
    for item in manifest["arrays"]:
        keys(item, ("name", "shape", "dtype", "role", "bytes", "sha256"), "array")
        array_name = name(item["name"], "array")
        require(array_name not in specs, "DUPLICATE_ARRAY", array_name)
        require(type(item["shape"]) is list and 1 <= len(item["shape"]) <= 2,
                "INPUT_RANK", array_name)
        shape = shape_check(tuple(item["shape"]))
        require(type(item["dtype"]) is str and item["dtype"] in DTYPES,
                "INPUT_DTYPE", array_name)
        require(item["role"] in ("weight", "activation", "diagnostic"),
                "INPUT_ROLE", array_name)
        size = elements(shape) * DTYPES[item["dtype"]][1]
        require(type(item["bytes"]) is int and item["bytes"] == size,
                "INPUT_BYTE_LENGTH", array_name)
        require(type(item["sha256"]) is str and DIGEST.fullmatch(item["sha256"]),
                "INPUT_DIGEST", array_name)
        specs[array_name] = ArraySpec(array_name, shape, item["dtype"],
                                      item["role"], size, item["sha256"])
        raw_bytes += size
        retained_bytes += elements(shape) * 8
    require(raw_bytes <= CAPSULE_BYTES_MAX, "CAPSULE_BYTES", str(raw_bytes))
    require(type(program["nodes"]) is list and
            1 <= len(program["nodes"]) <= NODES_MAX, "NODE_COUNT", "program")
    keys(program["outputs"], OUTPUT_LABELS, "outputs")
    nodes, by_id, used_inputs = [], {}, set()
    literal_count = terms = solve_work = element_work = peak_work = 0
    for item in program["nodes"]:
        keys(item, ("id", "op", "args", "attrs"), "node")
        node_id = name(item["id"], "node")
        require(node_id not in by_id, "DUPLICATE_NODE", node_id)
        require(type(item["op"]) is str, "OP_TYPE", node_id)
        require(type(item["args"]) is list and len(item["args"]) <= 32,
                "ARG_COUNT", node_id)
        args, arg_shapes, dependencies = [], [], set()
        for argument in item["args"]:
            if type(argument) is str:
                require(argument in by_id, "FORWARD_OR_UNKNOWN_REFERENCE", argument)
                previous = by_id[argument]
                args.append(argument)
                arg_shapes.append(previous.shape)
                dependencies.update(previous.dependencies)
            else:
                args.append(number(argument))
                arg_shapes.append(())
                literal_count += 1
        attrs, op = item["attrs"], item["op"]
        require(type(attrs) is dict, "ATTR_TYPE", node_id)
        node_terms = node_solve = 0

        def arity(count):
            require(len(args) == count, "OP_ARITY", node_id)

        if op == "input":
            arity(0)
            keys(attrs, ("name",), node_id)
            input_name = name(attrs["name"], "input")
            require(input_name in specs, "UNKNOWN_INPUT", input_name)
            require(input_name not in used_inputs, "DUPLICATE_INPUT_NODE", input_name)
            used_inputs.add(input_name)
            shape = specs[input_name].shape
            dependencies.add(input_name)
        elif op in ("add", "subtract", "multiply", "divide"):
            arity(2)
            keys(attrs, (), node_id)
            shape = broadcast(*arg_shapes)
        elif op == "matmul":
            arity(2)
            keys(attrs, (), node_id)
            a, b = arg_shapes
            require(len(a) in (1, 2) and len(b) in (1, 2),
                    "MATMUL_RANK", node_id)
            inner = b[0] if len(b) == 1 else b[-2]
            require(a[-1] == inner, "MATMUL_SHAPE", node_id)
            shape = (() if len(a) == 1 else (a[0],)) + \
                    (() if len(b) == 1 else (b[-1],))
            node_terms = elements(shape) * inner
        elif op == "slice":
            arity(1)
            keys(attrs, ("axis", "start", "stop"), node_id)
            require(len(arg_shapes[0]) >= 1, "SLICE_RANK", node_id)
            axis = integer(attrs["axis"], 0, len(arg_shapes[0]) - 1, "slice axis")
            start = integer(attrs["start"], 0, arg_shapes[0][axis] - 1, "slice start")
            stop = integer(attrs["stop"], start + 1, arg_shapes[0][axis], "slice stop")
            parts = list(arg_shapes[0]); parts[axis] = stop - start
            shape = tuple(parts)
        elif op == "transpose":
            arity(1)
            keys(attrs, (), node_id)
            require(len(arg_shapes[0]) == 2, "TRANSPOSE_RANK", node_id)
            shape = tuple(reversed(arg_shapes[0]))
        elif op in ("stack", "concat"):
            require(1 <= len(args) <= 32, "OP_ARITY", node_id)
            keys(attrs, ("axis",), node_id)
            rank = len(arg_shapes[0])
            if op == "stack":
                require(rank <= 1 and all(s == arg_shapes[0] for s in arg_shapes),
                        "STACK_SHAPE", node_id)
                axis = integer(attrs["axis"], 0, rank, "stack axis")
                parts = list(arg_shapes[0]); parts.insert(axis, len(args))
            else:
                require(rank in (1, 2) and all(len(s) == rank for s in arg_shapes),
                        "CONCAT_RANK", node_id)
                axis = integer(attrs["axis"], 0, rank - 1, "concat axis")
                require(all(all(s[j] == arg_shapes[0][j] for j in range(rank)
                                if j != axis) for s in arg_shapes),
                        "CONCAT_SHAPE", node_id)
                parts = list(arg_shapes[0]); parts[axis] = sum(s[axis] for s in arg_shapes)
            shape = tuple(parts)
        elif op in ("sum", "mean", "norm"):
            arity(1)
            keys(attrs, ("axis", "keepdims"), node_id)
            require(type(attrs["keepdims"]) is bool, "KEEPDIMS_TYPE", node_id)
            axis = attrs["axis"]
            if axis is None:
                shape = (1,) * len(arg_shapes[0]) if attrs["keepdims"] else ()
            else:
                axis = integer(axis, 0, len(arg_shapes[0]) - 1, "reduction axis")
                parts = list(arg_shapes[0])
                if attrs["keepdims"]:
                    parts[axis] = 1
                else:
                    parts.pop(axis)
                shape = tuple(parts)
        elif op == "clamp":
            arity(1)
            keys(attrs, ("min", "max"), node_id)
            lower, upper = number(attrs["min"]), number(attrs["max"])
            require(lower <= upper, "CLAMP_ORDER", node_id)
            literal_count += 2
            shape = arg_shapes[0]
        elif op in ("sigmoid", "silu", "f32_round"):
            arity(1)
            keys(attrs, (), node_id)
            shape = arg_shapes[0]
        elif op == "solve_ridge_small":
            arity(2)
            keys(attrs, ("lambda",), node_id)
            regularizer = number(attrs["lambda"])
            require(regularizer > 0, "RIDGE_LAMBDA", node_id)
            literal_count += 1
            a, b = arg_shapes
            require(len(a) == 2 and a[0] == a[1] and
                    a[0] <= SOLVE_DIMENSION_MAX and len(b) in (1, 2) and
                    b[0] == a[0], "RIDGE_SHAPE", node_id)
            shape = b
            columns = 1 if len(b) == 1 else b[1]
            node_solve = a[0] ** 3 + a[0] ** 2 * columns
        else:
            raise Rejected("UNKNOWN_OP", op)
        shape = shape_check(shape)
        output_bytes = elements(shape) * 8
        input_bytes = sum(elements(s) * 8 for s in arg_shapes)
        # These are deliberately conservative explicit-array allowances.
        # Native allocator workspaces are separately subject to the child cap.
        workspace = 2 * output_bytes + 4096
        if op in ("sigmoid", "silu"):
            workspace += 8 * input_bytes
        elif op == "norm":
            workspace += 4 * input_bytes + 4 * output_bytes
        elif op == "f32_round":
            workspace += output_bytes
        elif op == "solve_ridge_small":
            n = arg_shapes[0][0]
            columns = 1 if len(shape) == 1 else shape[1]
            workspace += 8 * (8 * n * n + 4 * n * columns + 8 * n)
        if op != "input":
            retained_bytes += output_bytes
        terms += node_terms
        solve_work += node_solve
        element_work += elements(shape)
        peak_work = max(peak_work, workspace)
        require(literal_count <= SCALAR_LITERALS_MAX, "LITERAL_COUNT", str(literal_count))
        require(terms <= MATMUL_TERMS_MAX, "MATMUL_WORK", str(terms))
        node = Node(node_id, op, tuple(args), canonical(attrs), shape,
                    tuple(sorted(dependencies)), node_terms, node_solve, workspace)
        nodes.append(node); by_id[node_id] = node
    outputs = tuple(program["outputs"][label] for label in OUTPUT_LABELS)
    for node_id in outputs:
        require(type(node_id) is str and node_id in by_id, "OUTPUT_REFERENCE", repr(node_id))
        node = by_id[node_id]
        require(node.shape == (OUTPUT_LENGTH,) and node.op == "f32_round",
                "OUTPUT_SHAPE_OR_ROUNDING", node_id)
    live = set()

    def visit(node_id):
        if node_id in live:
            return
        live.add(node_id)
        for arg in by_id[node_id].args:
            if type(arg) is str:
                visit(arg)
    for node_id in outputs:
        visit(node_id)
    require(len(live) == len(nodes), "DEAD_NODE", "all nodes must reach an output")
    storage = raw_bytes + retained_bytes + peak_work + 65_536
    require(storage <= ARRAY_STORAGE_BYTES_MAX, "ARRAY_STORAGE", str(storage))
    return Admission(program_bytes, capsule_manifest_bytes, sha(program_bytes),
                     sha(canonical(program)), sha(capsule_manifest_bytes),
                     tuple(specs.values()), tuple(nodes), outputs, literal_count,
                     terms, solve_work, element_work, raw_bytes, retained_bytes,
                     peak_work, storage)


@dataclass(frozen=True)
class Execution:
    replacement_f32le: bytes
    trace: tuple[dict, ...]
    report_json: bytes


def _sigmoid(x):
    z = np.exp(-np.abs(x))
    return np.where(x >= 0.0, 1.0 / (1.0 + z), z / (1.0 + z))


def _norm(x, axis, keepdims):
    scale = np.max(np.abs(x), axis=axis, keepdims=True)
    scaled = x / np.where(scale == 0.0, 1.0, scale)
    answer = scale * np.sqrt(np.sum(scaled * scaled, axis=axis, keepdims=True))
    return answer if keepdims else np.squeeze(answer, axis=axis)


def evaluate(admission: Admission, input_bytes: dict[str, bytes]) -> Execution:
    """Execute one admitted DAG. Input byte identities are rechecked here.

    Admission is recomputed from immutable original bytes, so caller-mutated
    cost/shape records cannot authorize execution. This function itself has no
    filesystem/network/model access. Use run_graph_once.py for process limits.
    """
    fresh = admit(admission.program_bytes, admission.capsule_manifest_bytes)
    require(fresh == admission, "ADMISSION_CHANGED", "re-admit exact bytes")
    require(type(input_bytes) is dict and set(input_bytes) == {s.name for s in fresh.arrays},
            "CAPSULE_KEYS", "exact declared arrays required")
    trace, values, source_views = [], {}, {}
    started_wall, started_cpu = time.monotonic(), time.process_time()

    def costs():
        return {"wall_seconds": time.monotonic() - started_wall,
                "cpu_seconds": time.process_time() - started_cpu,
                "process_peak_rss_bytes_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                "target_forwards": 0, "backwards": 0, "optimizer_steps": 0,
                "network_calls": 0}

    def check_time():
        observed = costs()
        require(observed["wall_seconds"] <= WALL_SECONDS_MAX, "WALL_BUDGET", "cooperative")
        require(observed["cpu_seconds"] <= CPU_SECONDS_MAX, "CPU_BUDGET", "cooperative")
        require(observed["process_peak_rss_bytes_linux"] <= RSS_BYTES_MAX, "RSS_BUDGET", "process peak")

    active_node = "input-validation"
    try:
        for spec in fresh.arrays:
            raw = input_bytes[spec.name]
            require(type(raw) is bytes and len(raw) == spec.bytes and sha(raw) == spec.sha256,
                    "CAPSULE_IDENTITY", spec.name)
            view = np.frombuffer(raw, dtype=DTYPES[spec.dtype][0]).reshape(spec.shape)
            require(np.isfinite(view).all(), "CAPSULE_NONFINITE", spec.name)
            source_views[spec.name] = view
        check_time()
        with np.errstate(over="raise", divide="raise", invalid="raise", under="ignore"):
            for node in fresh.nodes:
                active_node = node.id
                check_time()
                args = [values[arg] if type(arg) is str else np.asarray(arg, dtype="<f8")
                        for arg in node.args]
                attrs, op = json.loads(node.attrs_json), node.op
                node_wall, node_cpu = time.monotonic(), time.process_time()
                if op == "input":
                    result = source_views[attrs["name"]]
                elif op in ("add", "subtract", "multiply", "divide"):
                    fn = {"add": np.add, "subtract": np.subtract,
                          "multiply": np.multiply, "divide": np.divide}[op]
                    result = fn(*args)
                elif op == "matmul":
                    result = np.matmul(*args)
                elif op == "slice":
                    selection = [slice(None)] * args[0].ndim
                    selection[attrs["axis"]] = slice(attrs["start"], attrs["stop"])
                    result = args[0][tuple(selection)]
                elif op == "transpose":
                    result = args[0].T
                elif op == "stack":
                    result = np.stack(args, axis=attrs["axis"])
                elif op == "concat":
                    result = np.concatenate(args, axis=attrs["axis"])
                elif op in ("sum", "mean"):
                    fn = np.sum if op == "sum" else np.mean
                    result = fn(args[0], axis=attrs["axis"], keepdims=attrs["keepdims"])
                elif op == "norm":
                    result = _norm(args[0], attrs["axis"], attrs["keepdims"])
                elif op == "clamp":
                    result = np.clip(args[0], attrs["min"], attrs["max"])
                elif op == "sigmoid":
                    result = _sigmoid(args[0])
                elif op == "silu":
                    result = args[0] * _sigmoid(args[0])
                elif op == "solve_ridge_small":
                    a = args[0] + attrs["lambda"] * np.eye(args[0].shape[0], dtype="<f8")
                    result = np.linalg.solve(a, args[1])
                    del a
                elif op == "f32_round":
                    result = args[0].astype("<f4").astype("<f8")
                else:
                    raise Rejected("INTERNAL_OPCODE", op)
                value = np.array(result, dtype="<f8", order="C", copy=True)
                del result
                require(value.shape == node.shape, "RUNTIME_SHAPE", node.id)
                require(np.isfinite(value).all(), "RUNTIME_NONFINITE", node.id)
                value.setflags(write=False)
                values[node.id] = value
                trace.append({"node": node.id, "op": node.op, "shape": list(node.shape),
                              "f64le_sha256": sha(value.tobytes(order="C")),
                              "first_values": value.reshape(-1)[:8].tolist(),
                              "matmul_terms": node.matmul_terms,
                              "solve_work_units_proxy": node.solve_work_units,
                              "wall_seconds": time.monotonic() - node_wall,
                              "cpu_seconds": time.process_time() - node_cpu})
                check_time()
        packed = b"".join(values[node_id].astype("<f4").tobytes()
                          for node_id in fresh.outputs)
        require(len(packed) == 3 * OUTPUT_LENGTH * 4, "INTERNAL_OUTPUT_LENGTH", "F32")
        final_costs = costs()
        report = {"schema": "wsp-dag-execution-v1", "completed": True,
                  "admission": fresh.report(), "costs": final_costs,
                  "output_sha256": sha(packed), "output_bytes": len(packed),
                  "output_dtype": "f32le", "output_order": list(OUTPUT_LABELS),
                  "numpy_version": np.__version__,
                  "semantics": "F64 NumPy operations; terminal explicit IEEE F32 rounding. "
                               "No claim of cross-BLAS bit-identical intermediate arithmetic."}
        return Execution(packed, tuple(trace), canonical(report))
    except (Rejected, FloatingPointError, np.linalg.LinAlgError, MemoryError) as error:
        code = error.code if isinstance(error, Rejected) else type(error).__name__
        raise EvaluationFailure(code, f"{active_node}: {str(error)[:200]}", trace, costs()) from error
