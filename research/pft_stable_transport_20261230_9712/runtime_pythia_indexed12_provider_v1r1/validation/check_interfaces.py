"""Eight literal interface groups, nine API entries; zero ELF/model execution."""
import copy
import json
from pathlib import Path
import sys


def main(path):
    a = json.loads(Path(path).read_bytes())
    if a.get("authorized") is not True or a.get("mode") != "interfaces8":
        raise RuntimeError("INTERFACE_ADMISSION_REQUIRED")
    sys.path.insert(0, str(Path(a["source_root"]) / "prepared/workers/weight"))
    from weight_runtime.pythia_indexed12_contract import RequestBudget, load_profile
    from weight_runtime.hia_index_wire import accept_result, ELF_PIN, WireRejected
    from weight_runtime.errors import WeightError
    profile, records, traces = load_profile({}), [], []
    def budget():
        return RequestBudget("2", "a" * 64, 50304, profile["budgets"])
    def params(role="field", generation="2"):
        return {"inputs": {"generation": generation, "tokenizer_sha256": "a" * 64,
                           "input_ids": [3], "role": role}}
    def success(name, action, predicate):
        record = {"name": name, "pass": False}
        records.append(record)
        try:
            result = action()
        except BaseException as error:
            record["error"] = {"type": type(error).__name__, "code": getattr(error, "code", None)}
            raise
        record["returned"] = result
        if not predicate(result):
            raise AssertionError(name)
        record["pass"] = True
    def refusal(name, action, code):
        record = {"name": name, "expected_refusal": code, "pass": False}
        records.append(record)
        try:
            value = action()
        except (WeightError, WireRejected) as error:
            actual = str(error) if isinstance(error, WireRejected) else error.code
            record["refused"] = actual
            if actual != code:
                raise AssertionError(name + ":" + actual)
            record["pass"] = True
        except BaseException as error:
            record["error"] = {"type": type(error).__name__, "code": getattr(error, "code", None)}
            raise
        else:
            record["unexpected"] = value
            raise AssertionError(name)
    failure = None
    try:
        b = budget()
        success("role_field", lambda: b.begin(params()), lambda v: v["role"] == "field")
        success("role_parent", lambda: b.begin(params("parent_counterfactual")),
                lambda v: v["role"] == "parent_counterfactual" and b.counts["admitted"] == 2)
        refusal("old_generation", lambda: budget().begin(params(generation="1")), "FIELD_INPUT_IDENTITY")
        refusal("unknown_role", lambda: budget().begin(params("target_oracle")), "FIELD_ROLE")
        old = params()
        old["inputs"].pop("role")
        refusal("old_boolean_schema", lambda: budget().begin(old), "FIELD_INPUT_SCHEMA")
        buffers = [{"argument": 0, "kind": "readbuf", "byte_length": 512, "sha256": "b" * 64},
                   {"argument": 1, "kind": "readbuf", "byte_length": 6272, "sha256": "c" * 64}]
        call = {"expected_buffers": buffers, "generation": "2",
                "query_identity": {"bytes": 512, "sha256": "b" * 64},
                "body_identity": {"bytes": 6272, "sha256": "c" * 64}, "elf_identity": ELF_PIN}
        def double(code=12, abi=False):
            row = {"status": "abi_rejected" if abi else "returned", "mismatch": False,
                   "buffers": copy.deepcopy(buffers), "elapsed_ns": "0"}
            row.update({"abi_status": 1} if abi else {"values": [code]})
            return {"status": "returned", "termination_confirmed": True, "started": True, "returncode": 0,
              "report": {"schema": "hepta.hia.agent.native-observation.v1",
                "artifact_sha256": ELF_PIN["sha256"], "complete": True, "planned_cases": 1,
                "completed_cases": 1, "warmup": 0, "repetitions": 1, "measured_calls": 1,
                "observations": [row]}, "buffer_snapshots": [{"case": 0, "buffers": buffers}]}
        def wire(value):
            trace = {}
            traces.append(trace)
            return accept_result(value, call, trace)
        success("index12_not_boolean", lambda: wire(double()), lambda v: v["route"] == 12 and v["cell_index"] == 11)
        success("domain_parent", lambda: wire(double(0x80000000)), lambda v: v["route"] == 0)
        refusal("high32_ABI_not_truncated", lambda: wire(double(abi=True)), "ABI_OR_NATIVE_OBSERVATION_REJECTED")
        refusal("generation_not_parent", lambda: wire(double(0x80000003)), "GENERATION_MISMATCH")
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error)[:512]}
    result = {"schema": "pft.indexed12-literal-interface-controls.v1", "status": "passed" if failure is None else "failed", "error": failure,
      "groups": 8, "API_entries": len(records), "records": records, "wire_traces": traces,
      "synthetic_report_scope": "InterfaceDouble only; measured_calls fields are test data",
      "model_calls": 0, "ELF_invocations": 0, "VM_calls": 0, "native_calls": 0,
      "geometry_pack_calls": 0, "old_qualification_replays": 0}
    raw = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    if len(raw) > 65536:
        raise RuntimeError("CONTROL_OUTPUT_CAP")
    with (Path(a["output_root"]) / "INTERFACE_RESULT.json").open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise RuntimeError("CONTROL_SHORT_WRITE")
        stream.flush()
        import os
        os.fsync(stream.fileno())
    sys.stdout.buffer.write(raw); sys.stdout.buffer.flush()
    return 0 if failure is None else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
