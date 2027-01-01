"""Prepared small boundary controls; no checkpoint/gate-body acquisition."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
import resource
import signal
from pathlib import Path
import struct
import sys
import tempfile
import time
from types import SimpleNamespace

# The admitted operator must bind this absolute prepared worker directory.
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--worker-root", required=True)
parser.add_argument("--out", required=True)
ARGS = None
RESULT = {"schema": "hepta.pythia-field.boundary-controls.v1", "status": "not_started",
          "groups": [], "pretrained_model_loads": 0, "actual_gate_queries": 0,
          "real_checkpoint_reads": 0, "tokenization_calls": 0, "training_calls": 0,
          "synthetic_body_invocations": 0, "session_stub_forwards": 0,
          "whole_child_cpu_seconds": None, "whole_child_rss_bytes": None}


def require(ok, code):
    if not ok:
        raise AssertionError(code)


def group(name):
    result = {"name": name, "passed": False, "observations": []}
    RESULT["groups"].append(result)
    return result


def rejected(out, code, fn):
    from weight_runtime.errors import WeightError
    try:
        fn()
    except WeightError as error:
        require(error.code == code, "wrong_rejection_" + code)
        out["observations"].append({"expected": code, "observed": error.as_dict()})
    else:
        raise AssertionError("expected_rejection_" + code)


def literal_record(raw, shape):
    return {"shape": shape, "dtype": "float32", "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


EXPECTED_PACKAGE_SHA = "7ab1562baaaf307ba7fe6407259543e922a20a5ed13590cba8f1ff2c533faafc"
EXPECTED_PROFILE_SHA = "a4bab45de3e252b5e841002dfd3f9500f54d3f07b1154e85a96dfb04427b65df"


def source_snapshot(root):
    paths = [root / "worker.py"] + sorted((root / "weight_runtime").glob("*.py"))
    require(len(paths) == 18, "fixed_package_python_roster")
    observed = {}
    for path in paths:
        require(not path.is_symlink() and path.is_file() and path.stat().st_size <= (1 << 20),
                "source_file_type_or_cap")
        with path.open("rb") as stream:
            data = stream.read((1 << 20) + 1)
        require(len(data) <= (1 << 20), "source_file_read_cap")
        observed[path.relative_to(root).as_posix()] = hashlib.sha256(data).hexdigest()
    encoded = json.dumps(observed, sort_keys=True, separators=(",", ":")).encode()
    require(hashlib.sha256(encoded).hexdigest() == EXPECTED_PACKAGE_SHA, "frozen_package_pin")
    profile = (root / "weight_runtime" / "PYTHIA_FIELD_PROFILE_V1.json").read_bytes()
    require(len(profile) == 21824 and hashlib.sha256(profile).hexdigest() == EXPECTED_PROFILE_SHA,
            "frozen_profile_pin")
    return observed


def apply_control_limits():
    for kind, soft, hard in ((resource.RLIMIT_CPU, 30, 35),
            (resource.RLIMIT_AS, 8 << 30, 8 << 30), (resource.RLIMIT_FSIZE, 8 << 20, 8 << 20),
            (resource.RLIMIT_CORE, 0, 0), (resource.RLIMIT_NOFILE, 128, 128)):
        a, b = resource.getrlimit(kind)
        hard = hard if b == resource.RLIM_INFINITY else min(hard, b)
        soft = min(hard, soft if a == resource.RLIM_INFINITY else min(soft, a))
        resource.setrlimit(kind, (soft, hard))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    signal.alarm(60)
    RESULT["limits"] = {"CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "AS": list(resource.getrlimit(resource.RLIMIT_AS)), "wall_alarm_seconds": 60,
        "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0)}


def main(args):
    start, cpu = time.monotonic(), time.process_time()
    apply_control_limits()
    root, out = Path(args.worker_root).resolve(), Path(args.out).resolve()
    require(root.is_dir() and not out.exists(), "create_only_output")
    out.mkdir(mode=0o700)
    RESULT["source_before"] = source_snapshot(root)
    RESULT["control_source_before"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    sys.path.insert(0, str(root))
    from weight_runtime.pythia_field_contract import load_profile, software_metadata
    RESULT["environment_io"] = {}
    RESULT["environment"] = software_metadata(load_profile(RESULT["environment_io"]))
    import torch
    from weight_runtime.errors import digest, WeightError
    from weight_runtime.artifacts import ArtifactStore
    from weight_runtime.pythia_field_contract import RequestBudget, merge_retained_budget, read_exact
    from weight_runtime.pythia_field_engine import HeadTransaction
    from weight_runtime.pythia_field_loader import strict_state_copy
    from weight_runtime.providers import TorchProvider
    from weight_runtime.session import Session
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    RESULT["status"] = "running"
    RESULT["runtime"] = {"python": sys.version, "torch": torch.__version__,
                         "threads": torch.get_num_threads(), "fixture_scope": "TEST_ONLY"}

    g = group("request_budget_identity_types_and_separate_positions")
    limits = {"max_probe_attempts": 88, "max_tokens_per_probe": 64, "max_token_positions": 3}
    budget = RequestBudget("1", "a" * 64, 3, limits)
    good = {"inputs": {"generation": "1", "tokenizer_sha256": "a" * 64, "input_ids": [1, 2]}}
    r = budget.begin(good)
    require(r["ids"] == (1, 2) and r["positions"] == 2, "literal_prefix")
    for event in ("invoked", "returned", "validated"):
        budget.event(event, r)
    wrong = {"inputs": {**good["inputs"], "generation": "2"}}
    rejected(g, "FIELD_INPUT_IDENTITY", lambda: budget.begin(wrong))
    wrong = {"inputs": {**good["inputs"], "input_ids": [True]}}
    rejected(g, "FIELD_TOKENS", lambda: budget.begin(wrong))
    rejected(g, "FIELD_POSITION_CAP", lambda: budget.begin(good))
    require(budget.counts == {"attempted": 4, "admitted": 1, "invoked": 1, "returned": 1,
        "validated": 1, "positions_reserved": 2, "positions_invoked": 2,
        "positions_returned": 2, "positions_validated": 2}, "literal_counters")
    small = RequestBudget("1", "a" * 64, 3, {**limits, "max_probe_attempts": 1})
    small.begin({**good, "timeout_ms": 120000})
    rejected(g, "FIELD_REQUEST_CAP", lambda: small.begin(good))
    g.update(passed=True, budget=budget.counts, one_attempt_budget=small.counts)

    g = group("durable_completed_budget_merge_without_model_replay")
    zero = {"attempted": 0, "admitted": 0, "invoked": 0, "returned": 0, "validated": 0,
            "positions_reserved": 0, "positions_invoked": 0, "positions_returned": 0,
            "positions_validated": 0}
    a = {"schema": "hepta.weight.pythia-budget.v1", "generation": "1",
         "binding_id": "b" * 64, "counts": zero, "poisoned": False}
    b = {**a, "counts": {"attempted": 4, "admitted": 1, "invoked": 1, "returned": 1,
         "validated": 1, "positions_reserved": 2, "positions_invoked": 2,
         "positions_returned": 2, "positions_validated": 2}}
    require(merge_retained_budget(a, b) == b and merge_retained_budget(b, a) == b,
            "counter_maxima")
    require(merge_retained_budget({**a, "poisoned": True}, b)["poisoned"] is True,
            "poison_not_reset_by_reload")
    rejected(g, "FIELD_RETAINED_BUDGET",
             lambda: merge_retained_budget(a, {**b, "binding_id": "c" * 64}))
    rejected(g, "FIELD_RETAINED_BUDGET",
             lambda: merge_retained_budget(None, {**b, "counts": {**b["counts"], "returned": 2}}))
    rejected(g, "FIELD_RETAINED_BUDGET",
             lambda: merge_retained_budget(None, {**b, "counts": {**b["counts"], "attempted": True}}))
    g.update(passed=True, merged=b)

    g = group("fixed_read_identity_and_no_symlink")
    raw = b"TEST_ONLY_BOUND_BYTES"
    path = out / "bound.bin"
    path.write_bytes(raw)
    pin = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    counts = {}
    require(read_exact(path, pin, counts) == raw, "bound_read")
    rejected(g, "FIELD_FILE_IDENTITY", lambda: read_exact(path, {**pin, "sha256": "0" * 64}, counts))
    link = out / "link.bin"
    link.symlink_to(path)
    rejected(g, "FIELD_PATH", lambda: read_exact(link, pin, counts))
    require(counts["file_bytes_returned"] == 2 * len(raw) and
            counts["file_identity_validated"] == 1, "returned_not_validated")
    g.update(passed=True, io=counts, original_pin=pin)

    g = group("raw_f32_artifact_complete_bytes_and_descriptor")
    store = ArtifactStore(out / "raw_store", 1 << 20, 8 << 20)
    data = struct.pack("<f", 1.0) * 50304
    ref = store.put_bytes(data, "TEST_ONLY_full_logits", {"shape": [1, 50304], "dtype": "float32",
                          "byte_order": "little", "generation": "1"}, ".f32le")
    require(ref["byte_length"] == 201216 and
            ref["sha256"] == hashlib.sha256(data).hexdigest() and
            Path(ref["path"]).read_bytes() == data and store.ref(ref["artifact_id"]) == ref,
            "complete_raw_artifact")
    rejected(g, "INVALID_ARGUMENT", lambda: store.put_bytes(data, "bad", {}, "../bad"))
    g.update(passed=True, artifact=ref)

    class Body(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.embed_in = torch.nn.Embedding(3, 128)
            with torch.no_grad():
                self.embed_in.weight.zero_()
                self.embed_in.weight[1, 0] = 1
                self.embed_in.weight[2, 0] = -1

        def forward(self, input_ids):
            RESULT["synthetic_body_invocations"] += 1
            return self.embed_in(input_ids)

    class Synthetic(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.gpt_neox = Body()
            self.lm_head = torch.nn.Linear(128, 50304, bias=False)
            self.aux = torch.nn.ParameterList([torch.nn.Parameter(torch.tensor([float(i)]))
                                              for i in range(74)])
            with torch.no_grad():
                self.lm_head.weight.zero_()
            self.failure = None

        def forward(self, input_ids):
            value = self.gpt_neox(input_ids)
            if self.failure == "after_body":
                raise RuntimeError("TEST_ONLY_AFTER_BODY")
            if self.failure == "corrupt_aux":
                with torch.no_grad():
                    self.aux[0].add_(1)
            return SimpleNamespace(logits=self.lm_head(value))

    class TestRouter:
        """An explicit test double; no real body/center/radius is accepted."""
        def __init__(self):
            self.records = []

        def query(self, raw):
            rec = {"returned": True, "route": int(raw[:4] == struct.pack("<f", 1.0)),
                   "hidden_sha256": hashlib.sha256(raw).hexdigest(), "scope": "TEST_ONLY"}
            self.records.append(rec)
            return rec

    parent_raw = bytes(50304 * 128 * 4)
    embedding_raw = bytes(512) + struct.pack("<f", 1.0) + bytes(508) + struct.pack("<f", -1.0) + bytes(508)
    parent_state = {"gpt_neox.embed_in.weight": literal_record(embedding_raw, [3, 128]),
                    "lm_head.weight": literal_record(parent_raw, [50304, 128])}
    for i in range(74):
        parent_state["aux." + str(i)] = literal_record(struct.pack("<f", float(i)), [1])
    expected_selected = bytearray(parent_raw)
    for row, value in zip((0, 2502, 4797), (2.0, 3.0, 4.0)):
        expected_selected[row * 512:row * 512 + 4] = struct.pack("<f", value)
    selected_pin = literal_record(bytes(expected_selected), [50304, 128])
    del expected_selected
    model = Synthetic().eval().requires_grad_(False)
    candidate = torch.zeros((3, 128), dtype=torch.float32)
    candidate[:, 0] = torch.tensor([2.0, 3.0, 4.0])
    engine = HeadTransaction(model, model.gpt_neox, model.lm_head, TestRouter(),
                             candidate, parent_state, selected_pin)

    def observed_state_matches():
        for key, tensor in model.state_dict().items():
            value = tensor.detach().numpy().tobytes(order="C")
            require(literal_record(value, list(tensor.shape)) == parent_state[key], "all76_parent")
        require(all(not m._forward_hooks and not m._forward_pre_hooks for m in model.modules()),
                "no_owned_hooks_left")

    g = group("one_body_full_head_candidate_then_parent")
    for ids, expected_route, values in (([1, 1], 1, (2.0, 3.0, 4.0)), ([2], 0, (0.0, 0.0, 0.0))):
        record = {}
        try:
            engine.begin(record, len(ids))
            with torch.inference_mode():
                returned = model(torch.tensor([ids], dtype=torch.long))
            require(tuple(returned.logits.shape) == (1, len(ids), 50304), "full_head_shape")
            require(record["body_invocations"] == record["head_invocations"] == record["head_returns"] == 1,
                    "one_body_one_head")
            expected_last = bytearray(50304 * 4)
            for row, value in zip((0, 2502, 4797), values):
                expected_last[row * 4:row * 4 + 4] = struct.pack("<f", value)
            require(returned.logits[0, -1].numpy().tobytes() == bytes(expected_last) and
                    record["selected_route"] == expected_route, "literal_full_vocab")
        finally:
            require(engine.finish() == [], "clean_restore")
        observed_state_matches()
        g["observations"].append(record)
    g["passed"] = True

    g = group("partial_forward_and_unexpected_state_restore")
    for mode, expected_code in (("after_body", None), ("corrupt_aux", "FIELD_SELECTED_STATE")):
        model.failure, record = mode, {}
        try:
            engine.begin(record, 1)
            with torch.inference_mode():
                model(torch.tensor([[1]], dtype=torch.long))
        except RuntimeError as error:
            require(mode == "after_body" and str(error) == "TEST_ONLY_AFTER_BODY", "primary_runtime_error")
        except WeightError as error:
            require(error.code == expected_code, "primary_state_error")
        else:
            raise AssertionError("failure_missing")
        finally:
            require(engine.finish() == [], "failure_restore")
        observed_state_matches()
        g["observations"].append(record)
    model.failure = None
    require(RESULT["synthetic_body_invocations"] == 4, "four_synthetic_bodies")
    g["passed"] = True

    g = group("strict_copy_unique_head_alias_only")
    mapped = {("embed_out.weight" if k == "lm_head.weight" else k): v.detach().clone()
              for k, v in model.state_dict().items()}
    load_trace = {}
    strict_state_copy(model, mapped, torch, load_trace)
    require(load_trace == {"strict_load": {"mode": "unique_legacy_head_rename",
        "attempted": 1, "returned": 1, "validated": 1,
        "tensor_values_modified_before_load": False}}, "strict_load_trace")
    rejected(g, "FIELD_CHECKPOINT_ROSTER", lambda: strict_state_copy(model, {}, torch, {}))
    wrong = dict(mapped)
    wrong["other_head.weight"] = wrong.pop("embed_out.weight")
    rejected(g, "FIELD_CHECKPOINT_KEYS", lambda: strict_state_copy(model, wrong, torch, {}))
    observed_state_matches()
    g.update(passed=True, load_trace=load_trace, real_checkpoint_admission=False)

    g = group("real_session_artifact_evidence_within_request_context")
    holder = {"active": False, "json_inside": [], "entries": 0, "exits": 0}

    class RecordingStore(ArtifactStore):
        def put_json(self, value, kind="evidence"):
            require(holder["active"], "evidence_outside_lease")
            holder["json_inside"].append(kind)
            return super().put_json(value, kind)

    class InterfaceDouble(TorchProvider):
        """Only tests the Session bridge; its forward does not call a model."""
        name = "TEST_ONLY_SESSION_LEASE"
        def prepare_inputs(self, inputs):
            require(holder["active"] and inputs == {"fixture": 1}, "prepare_within_lease")
            return (), {}, {"examples": 1}

        @contextmanager
        def request_context(self, params, intervention=False):
            require(not holder["active"] and not intervention, "exclusive_fixture_lease")
            holder["entries"] += 1
            holder["active"] = True
            lease = {}
            try:
                yield lease
                require("session_evidence" in lease, "session_evidence_before_release")
                lease["receipt"] = self.store.put_json({"TEST_ONLY": True, "held": True}, "test-generation")
            finally:
                holder["active"] = False
                holder["exits"] += 1

        def forward(self, args, kwargs):
            require(holder["active"], "forward_within_lease")
            RESULT["session_stub_forwards"] += 1
            return {"output": torch.tensor([[1.0, 2.0]], dtype=torch.float32)}

    test_store = RecordingStore(out / "session_store", 1 << 20, 8 << 20)
    double = InterfaceDouble(torch.nn.Linear(1, 1, bias=False), {"fixture": "TEST_ONLY"}, test_store)
    session = Session("test-only-lease")
    session.provider, session.store = double, test_store
    response = session.probe({"inputs": {"fixture": 1}})
    require(holder == {"active": False, "json_inside": ["probe", "test-generation"],
                       "entries": 1, "exits": 1} and response["generation_receipt"]["kind"] == "test-generation" and
            session.forward_examples == 1, "session_lease_result")
    session.close({})
    g.update(passed=True, holder=holder, response=response, fixed_pythia_loader_exercised=False)
    require(len(RESULT["groups"]) == 8 and all(g["passed"] for g in RESULT["groups"]), "all_groups")
    RESULT["source_after"] = source_snapshot(root)
    RESULT["control_source_after"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    require(RESULT["source_after"] == RESULT["source_before"] and
            RESULT["control_source_after"] == RESULT["control_source_before"], "source_unchanged")
    RESULT.update(status="completed", elapsed_seconds_before_serialization=time.monotonic() - start,
                  cpu_seconds_before_serialization=time.process_time() - cpu)


if __name__ == "__main__":
    ARGS = parser.parse_args()
    try:
        main(ARGS)
    except BaseException as error:
        RESULT.update(status="failed", error={"type": type(error).__name__, "message": str(error)[:2048]})
        raise
    finally:
        raw = (json.dumps(RESULT, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        require(len(raw) <= 262144, "control_report_cap")
        # The outer operator must preserve stdout even if this create-only write fails.
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
        if ARGS is not None and Path(ARGS.out).is_dir():
            with (Path(ARGS.out) / "CONTROLS.json").open("xb") as stream:
                require(stream.write(raw) == len(raw), "control_short_write")
                stream.flush()
