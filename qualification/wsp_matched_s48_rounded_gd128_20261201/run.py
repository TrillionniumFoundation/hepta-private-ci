"""DRAFT source-bound original adapter for one rounded exact-gradient GD128.

No model, graph, H, new matrix, solver, private-data search, or provider call.
A DRAFT protocol is refused before input bytes. The final execution profile
and paths are not fixed by this file; cloud delivery is a separate gate.
"""
import time
START_WALL = time.monotonic()
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import traceback
from fractions import Fraction as F

LIMITS = dict(body_cpu_seconds=110, body_wall_seconds=135,
              child_cpu_soft_hard=[120, 125], address_space_bytes=536870912,
              scientific_output_bytes=25165824, record_bytes=16777216,
              minimum_disk_reserve_bytes=67108864, maximum_files=96)
EXPECTED = dict(primitives_completed=4145705, primitive_attempts=4145705,
                iterations_completed=128, gradient_components_completed=18816,
                iterate_RN_completed=18816, final_RN_completed=147,
                rows_completed=657)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def parsed(raw):
    def unique(rows):
        value = {}
        for key, item in rows:
            if key in value:
                raise ValueError("duplicate JSON key")
            value[key] = item
        return value
    def invalid(value):
        raise ValueError("nonfinite JSON constant")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def encode(value):
    def convert(item):
        if isinstance(item, F):
            return dict(numerator_hex=format(item.numerator, "x"),
                        denominator_hex=format(item.denominator, "x"))
        if type(item) is bytes:
            return dict(type="bytes", **pin(item))
        if type(item) is dict:
            return {str(k): convert(v) for k, v in item.items()}
        if type(item) in (tuple, list):
            return [convert(v) for v in item]
        if item is None or type(item) in (bool, int, float, str):
            return item
        raise TypeError("bounded explicit record types only")
    return (json.dumps(convert(value), sort_keys=True, separators=(",", ":"),
                       allow_nan=False)+"\n").encode()


def sync(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read(path, expected, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        first = os.fstat(fd)
        if not stat.S_ISREG(first.st_mode) or first.st_size > cap:
            raise ValueError("bounded regular complete input")
        with os.fdopen(fd, "rb", closefd=False) as handle:
            raw = handle.read(cap+1)
        last = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if tuple(getattr(first, k) for k in fields) != tuple(getattr(last, k) for k in fields):
            raise ValueError("input changed during read")
        if len(raw) > cap or pin(raw) != expected:
            raise ValueError("complete byte pin")
        return raw
    finally:
        os.close(fd)


class Store:
    def __init__(self, root):
        self.root = Path(root)
        if not self.root.parent.is_dir():
            raise ValueError("existing independent output parent required")
        free = os.statvfs(self.root.parent)
        if free.f_bavail * free.f_frsize < LIMITS["minimum_disk_reserve_bytes"]:
            raise OSError("unchanged64MiB free-space gate")
        self.root.mkdir(mode=0o700, exist_ok=False)
        sync(self.root.parent)
        self.total, self.files = 0, {}

    def put(self, name, raw):
        if (Path(name).name != name or name in ("", ".", "..")
                or type(raw) is not bytes or name in self.files
                or len(self.files) >= LIMITS["maximum_files"]
                or len(raw) > LIMITS["record_bytes"]
                or self.total+len(raw) > LIMITS["scientific_output_bytes"]):
            raise ValueError("owned output name/count/byte limit")
        path = self.root/name
        with path.open("xb") as handle:
            if handle.write(raw) != len(raw):
                raise OSError("short output write")
            handle.flush()
            os.fsync(handle.fileno())
        sync(self.root)
        if path.read_bytes() != raw:
            raise ValueError("full saved-byte readback")
        self.files[name] = pin(raw)
        self.total += len(raw)
        return self.files[name]

    def json(self, name, value):
        return self.put(name, encode(value))


def main():
    protocol_path, expected_protocol_sha, manifest_path, output = sys.argv[1:]
    source = Path(__file__).resolve().parent
    raw_protocol = Path(protocol_path).read_bytes()
    if (len(raw_protocol) > 65536
            or hashlib.sha256(raw_protocol).hexdigest() != expected_protocol_sha):
        raise ValueError("complete actual protocol")
    p = parsed(raw_protocol)
    if (p["status"] != "FROZEN_FOR_ONE_ORIGINAL_ROUNDED_EXACT_GRADIENT_GD128"
            or p["input_manifest"] is None or p["execution_profile"] is None):
        raise ValueError("DRAFT has no original execution authority")
    if p["limits"] != LIMITS or p["complete_original_work_census"] != EXPECTED:
        raise ValueError("unchanged numerical/resource contract")
    if not sys.dont_write_bytecode or len(os.sched_getaffinity(0)) != 1:
        raise ValueError("bytecode disabled and externally selected single CPU")
    resource.setrlimit(resource.RLIMIT_CPU, tuple(LIMITS["child_cpu_soft_hard"]))
    resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"],)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["record_bytes"],)*2)
    source_bytes = {}
    for name, expected in p["source_files"].items():
        if Path(name).name != name:
            raise ValueError("flat complete source contract")
        source_bytes[name] = read(source/name, expected, 65536)
    if {"matched_gd128", "inner_primal", "input_binding"} & set(sys.modules):
        raise ValueError("no preloaded scientific modules")
    sys.path.insert(0, str(source))
    import input_binding as I
    import inner_primal as RN
    import matched_gd128 as G
    for name, module in (("input_binding", I), ("inner_primal", RN),
                         ("matched_gd128", G)):
        if Path(module.__file__).resolve() != source/(name+".py"):
            raise ValueError("actual imported source origin")
    method = parsed(source_bytes["METHOD_DRAFT.json"])
    checker = parsed(source_bytes["ORIGINAL_CHECKER_PROTOCOL.json"])
    if (method["input_files"] != checker["input_files"]
            or method["method"]["support_rows"] != list(G.SUPPORT)
            or method["method"]["iterations"] != 128
            or method["method"]["tau"] != "1/4503599627370496"
            or method["work_census"]["complete_original_rational_primitives"] != 4145705
            or G.MAX_OPS != 5000000 or G.MAX_BITS != 16384 or RN.MAX_BITS != 8192):
        raise ValueError("frozen method/old-input/source constants")
    store = Store(output)
    audit = {}
    progress = dict(phase="INPUT_AUTHENTICATION",
                    numerical_decode_started=False, numerical_decode_complete=False,
                    core_calls_started=0, core_calls_returned=0,
                    blocks_attempted=[], blocks_durable=[])
    saved_blocks = set()
    attempted_blocks = set()
    failure, scientific_result = None, None

    def clock_gate():
        if time.process_time() > 110 or time.monotonic()-START_WALL > 135:
            raise TimeoutError("complete body110CPU/135wall")

    def budget():
        clock_gate()
        done = audit.get("iterations_completed", 0)
        complete_blocks = done//8
        for number in range(1, complete_blocks+1):
            if number in saved_blocks:
                continue
            if number in attempted_blocks:
                raise OSError("a previously attempted block is not retried")
            stop, start = 8*number, 8*(number-1)
            rows = audit["trajectory"][start:stop]
            if len(rows) != 8 or [x["iteration"] for x in rows] != list(range(start+1, stop+1)):
                raise ValueError("monotone complete8-iteration checkpoint")
            attempted_blocks.add(number)
            progress["blocks_attempted"].append(number)
            entry = store.json("ITERATIONS_%03d_%03d.json" % (start+1, stop),
                               dict(iterations=rows, range=[start+1, stop],
                                    cumulative_rounding_L1=audit["cumulative_rounding_L1"],
                                    arithmetic=dict(audit["arithmetic"])))
            saved_blocks.add(number)
            progress["blocks_durable"].append(dict(number=number, pin=entry))
            clock_gate()

    try:
        store.put("ACTUAL_PROTOCOL.original.json", raw_protocol)
        store.json("SOURCE_AUTHENTICATED.json",
                   dict(files={n:pin(b) for n,b in source_bytes.items()},
                        source_sha256=expected_protocol_sha,
                        execution_profile=p["execution_profile"],
                        observed=dict(python=sys.version,
                                      affinity=sorted(os.sched_getaffinity(0))),
                        no_numpy_or_model=True))
        config_raw = read(manifest_path, p["input_manifest"], 65536)
        config = parsed(config_raw)
        if set(config) != set(checker["input_files"]) or len(config) != 5:
            raise ValueError("exact original five logical inputs")
        blobs = {name: read(config[name], expected, 2<<20)
                 for name, expected in checker["input_files"].items()}
        store.put("INPUTS.original.json", config_raw)
        for name, raw in blobs.items():
            store.put("ORIGINAL_"+name+".bin", raw)
        budget()
        admitted = I.authenticate(blobs, checker)
        # The unchanged decoder authenticates all archive members. Its returned
        # interface omits outer/lambda; expose those same pinned raw payloads,
        # without reconstructing A or deriving new multipliers.
        matrix_payload = I.arrays(blobs["matrix"], checker["matrix_arrays"])
        vector_payload = I.arrays(blobs["vectors"], checker["vector_arrays"])
        if (matrix_payload["matrix"] != admitted["matrix"]
                or matrix_payload["inner"] != admitted["inner"]
                or matrix_payload["parent_q"] != admitted["parent_q"]
                or vector_payload["point"] != admitted["point"]):
            raise ValueError("same authenticated payload interface")
        store.json("ALL_INPUTS_AUTHENTICATED.json",
                   dict(whole=checker["input_files"], rows=657, columns=147,
                        source_numeric_conditions_requalified=False,
                        reconstructed_matrix=False, numerical_decode_started=False))
        progress.update(phase="EXACT_DYADIC_DECODE",
                        numerical_decode_started=True)

        def values(raw, count):
            words = RN.words(raw, count)
            decoded = []
            for i, word in enumerate(words):
                if i % 128 == 0:
                    budget()
                decoded.append(RN.rational_word(word))
            return tuple(decoded)

        coefficients = values(admitted["matrix"], 657*147)
        matrix = tuple(coefficients[i*147:(i+1)*147] for i in range(657))
        inner = values(admitted["inner"], 657)
        outer = values(matrix_payload["outer"], 657)
        parent = values(admitted["parent_q"], 147)
        anchor = values(admitted["point"], 147)
        multipliers = values(vector_payload["multipliers"], 657)
        progress.update(numerical_decode_complete=True, phase="SINGLE_CORE_CALL",
                        core_calls_started=1)
        scientific_result = G.original_gd(matrix, inner, outer, parent, anchor, multipliers,
                                          budget=budget, audit=audit)
        progress["core_calls_returned"] = 1
        candidate_pin = store.put("REPRESENTED_Q147.f64",
                                  scientific_result["represented_Q"])
        store.json("SCIENTIFIC_RETURN.original.json", scientific_result)
        store.json("FULL_PRIVATE_TRACE.json", audit)
        actual = {k: audit["arithmetic"][k] if k in audit["arithmetic"] else audit[k]
                  for k in EXPECTED}
        if actual != EXPECTED or saved_blocks != set(range(1,17)):
            raise ValueError("complete actual primitive/word/block census")
        budget()
        result = dict(schema="hepta-matched-s48-rounded-gd128-adapter-result-v1",
                      status="COMPLETE", source_protocol_sha256=expected_protocol_sha,
                      scientific_result=scientific_result,
                      candidate_file=dict(path="REPRESENTED_Q147.f64", **candidate_pin),
                      complete_original_census=actual, progress=progress,
                      no_model_or_DP_execution=True, no_quality_claim=True,
                      original_R0_gate_changed=False, production_adoption=False)
    except BaseException as exc:
        failure = exc
        result = dict(schema="hepta-matched-s48-rounded-gd128-adapter-result-v1",
                      status="FAILED", source_protocol_sha256=expected_protocol_sha,
                      error=dict(type=type(exc).__name__, message=str(exc)[:2048]),
                      progress=progress, scientific_component_returned=scientific_result is not None,
                      automatic_retry=False, production_adoption=False)
        try:
            store.json("FAILED_PREFIX.json", dict(audit=audit, progress=progress,
                       returned_scientific_component=scientific_result))
            store.put("TRACEBACK.txt", traceback.format_exc().encode())
        except BaseException as retention:
            result["prefix_retention_error"] = dict(type=type(retention).__name__,
                                                   message=str(retention)[:1024])
    finally:
        result.update(files=dict(store.files), self_cpu_before_final=time.process_time(),
                      wall_before_final=time.monotonic()-START_WALL,
                      whole_owner_wait4_required=True,
                      final_write_and_interpreter_tail_charged_by_owner=True,
                      body_counts_not_added_to_inclusive_owner_cost=True)
        store.json("RESULT.json", result)
        print(json.dumps(dict(status=result["status"],
                              core_calls_started=progress["core_calls_started"],
                              core_calls_returned=progress["core_calls_returned"],
                              source_protocol_sha256=expected_protocol_sha),
                         sort_keys=True), flush=True)
    if failure is not None:
        raise failure


if __name__ == "__main__":
    main()
