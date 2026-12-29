"""Offline consumer probes. No authority, adoption, remote calls or issued credentials."""
import argparse
from collections import Counter
import ctypes as ct
from hashlib import sha256, sha1
from itertools import product
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np

from . import credit
from .credit import Q, even, truncate
from .materialize import BASE, PINS, require

PORT = "qualification/cell_circuit_route_20261208"
IO = "tools/hcsn/editing_continuation_20261228/native_bridge/hardening_v2"
SAVED = "research/hcsn_continuation_20261228/editing/native_bridge"
HISTORY = "research/chain_hepta_adoption_20261228/sealed_readout"
AGENT = "research/agentd_integration_528c"
HIA = "57da1c115aa860d0c545f6534ed3608aa80e0ed1d587e35fef8bc3e707c3fd92"


def digest(data):
    return sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def verified_copy(src, work):
    count = 0
    for key, group in PINS["sources"].items():
        for name, record in group["files"].items():
            raw = (src/key/name).read_bytes()
            require(digest(raw) == record["sha256"] and
                    sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() == record["blob"], name)
            dst = work/key/name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(raw)
            count += 1
    return count


def invoke(*command, cwd, data=""):
    p = subprocess.run(command, cwd=cwd, text=True, input=data, capture_output=True)
    require(p.returncode == 0, p.stdout[-500:]+p.stderr[-500:])
    return p.stdout+p.stderr


def originals(work):
    source = work/"agent"
    out = work/"io-probes"
    invoke(sys.executable, "-IB", "-W", "error", "python_controls.py", out, "outer.py", "io_probe.py",
           cwd=source/IO)
    result = read(out/"FINISH.json")
    require(result["status"] == "passed" and len(result["completed"]) == 5 and not result["new_model_calls"]
            and not result["new_native_calls"], "five outer tests")
    p = invoke(sys.executable, "-B", "-m", "unittest", "test_native_inference_port", cwd=source/PORT)
    require("Ran 7 tests" in p and p.strip().endswith("OK"), "port tests")
    node = invoke("node", "--test", "--test-reporter=tap", "apps/hepta-control-ui/test/agentd_bridge.test.js",
                  "apps/hepta-browser/test/agentd-service.test.js", cwd=source)
    require("# pass 9" in node and "# fail 0" in node and "# skipped 0" in node, "JS tests")
    joint = work/"joint/research/chain_joint_replay_20261228/phase_108_joint"
    results = invoke(sys.executable, "-IB", "test108.py", cwd=joint)
    require("Ran 26 tests" in results and results.strip().endswith("OK"), "controlled replay tests")
    encoded = invoke(sys.executable, "-IB", "verify108.py", "--require-complete", cwd=joint)
    require(encoded == (joint/"verified108.json").read_text(), "ordinary request audit")
    old = json.loads(encoded)
    require(old["aggregate"]["task_inputs"] == old["aggregate"]["revocation_probes"] == 1 and
            all(old[k] is False for k in ("ordinary_credit", "ordinary_learning_capture",
                                          "effective_model_improvement", "production", "third_party_adoption")),
            "historical scope")
    return dict(python_outer_controls=5, native_port_preflight=7, agentd_js=9,
                archived_record_tests=26, archive_check_sha256=digest(encoded.encode()),
                simulated_subprocesses=sum(r["probe_dispatch_attempts"] for r in result["completed"]))


class NativeSum:
    def __init__(self, dll):
        self.dot = dll.q24_dot
        self.dot.argtypes = (ct.c_void_p, ct.c_uint64, ct.c_void_p, ct.c_uint64)
        self.dot.restype = ct.c_uint64
        self.calls = 0

    def __call__(self, features, weights):
        pairs = np.column_stack([features, weights]).astype("<i8")
        products = [int(x)*int(w) for x, w in pairs]
        require(abs(pairs).max() <= 8*Q and sum(map(abs, products)) < (1 << 63), "HIA range")
        result = np.empty(1, "<i8")
        status = self.dot(pairs.ctypes.data, pairs.nbytes, result.ctypes.data, result.nbytes)
        self.calls += 1
        require(status == 0 and int(result[0]) == sum(products), "HIA accumulation")
        return int(result[0])


def native(work, existing):
    if existing:
        require(digest(existing.read_bytes()) == HIA, "HIA artifact")
        return NativeSum(ct.CDLL(str(existing.resolve())))
    from ..renewal_evidence_20261228.qualify_hia import build
    directory = work/"hia"
    directory.mkdir()
    libraries, report = build(directory)
    require(report["q24_dot"]["artifact_sha256"] == HIA, "compiled identity")
    return NativeSum(libraries["q24_dot"])


def history(work):
    sys.path.insert(0, str(work/"journal"/HISTORY))
    import compare_traces
    import journal
    import counts
    paths = sorted(compare_traces.paths())
    totals = journal.model()
    require(totals == [3, 9, 27, 82, 254], "path totals")
    fingerprint = digest("".join(s+"\n" for s in paths).encode())
    require(fingerprint in (work/"journal"/HISTORY/"TRACE_CHECKS.md").read_text(), "paper path identity")
    actual, terminal = [], Counter()
    for symbols in product("01234567", repeat=5):
        state = 0
        for symbol in symbols:
            state = counts.STEPS[state].get(symbol)
            if state is None:
                break
        if state is not None:
            actual.append("".join(symbols))
            terminal[state] += 1
    require(paths == actual, "two independent path enumerations")
    return dict(abstract_prefix_counts=totals, five_step_end_states=[terminal[i] for i in range(4)],
                examined=8**5, accepted=len(paths), ordered_list=fingerprint, native_replays_here=0)


def quantize(x):
    x = np.asarray(x, dtype=float)
    require(np.isfinite(x).all() and np.max(abs(x)) <= 8., "bounded Q24")
    return np.rint(x*Q).astype("<i8")


def archived(work, dot):
    import check
    target = work/"base"/SAVED
    fixtures = target/"fixtures"
    expected, paths = check.reference(fixtures)
    for group in paths.values():
        for path, pin in group.items():
            require(digest((fixtures/path).read_bytes()) == pin, "fixture hash")
    summary = read(work/"agent"/AGENT/"bridge_result.json")
    raw = (target/"native_qualification/stdout.json").read_bytes()
    require(digest(raw) == summary["reference"], "old Rust archive")
    archive = json.loads(raw)
    require(archive.pop("schema").endswith(".v1"), "original schema")
    normalized = digest(json.dumps(archive, sort_keys=True, separators=(",", ":")).encode())
    require(normalized == summary["normalized_original"] == summary["normalized_v2"], "V2 reference")
    require(archive["passed"] and len(archive["checks"]) == 45 and all(c["passed"] for c in archive["checks"]),
            "archived verdict")
    rows = {(r["case"], r["projection"], r["row"]): r["output"] for r in archive["rows"]}
    require(len(rows) == len(archive["rows"]) == 16, "archive length")

    def q24_words(words):
        return quantize(np.array(words, "<u4").view("<f4"))

    count = differing = 0
    for case in read(fixtures/"CASES.json")["cases"]:
        frame = read(fixtures/case["frame_path"])
        width = frame["context"]["width"]
        for projection in case["projections"]:
            head = read(fixtures/projection["path"])
            w = q24_words(head["weights"]).reshape(4, width)
            b = q24_words(head["bias"]).tolist()
            for i, x in enumerate(q24_words(frame["hidden"]).reshape(-1, width)):
                key = case["name"], projection["name"], i
                sums = [dot(x, row) for row in w]
                projected = [even(y)+bias for y, bias in zip(sums, b, strict=True)]
                truncated = [truncate(y+bias*Q, Q) for y, bias in zip(sums, b, strict=True)]
                differing += sum(l != r for l, r in zip(projected, truncated, strict=True))
                r = rows[key]
                require(projected == expected[key]["q24"] == r["features_q24"] == r["echo_q24"]
                        and [-v for v in projected] == r["negate_q24"], "archived mismatch")
                require(r["cache_entries"] == 1 and all(r[k] is True for k in (
                    "borrowed_authority_deny_all", "rejected_revoked_access", "shared_allocation",
                    "rejected_stale_lease", "rejected_wrong_head_generation")), "recorded posture")
                count += 1
    return dict(archived_rust_checks=len(archive["checks"]), archived_rows_verified_against_hia=count,
                wrong_rounding_different_lanes=differing, normalized_sha256=normalized,
                new_rust_runs=0, v2_full_raw_available_here=False)


def recorded(work):
    data = read(work/"agent"/AGENT/"agentd_second.json")
    values = []
    for key in data["primary_runs"]:
        row = data["runs"][key]["summary"][-1]
        hit = re.search(r"(\d+) passed, (\d+) skipped", row)
        values.append(tuple(map(int, hit.groups())))
    passed, skipped = map(sum, zip(*values, strict=True))
    require(passed == data["primary_pass"] and skipped == data["primary_skip"] and not data["external_market"],
            "historical Agentd groups")
    paired = read(work/"paired"/"research/chain_hepta_adoption_20261228/paired_delivery/summary.json")
    require(paired["initial_kept"] and not paired["settled"], "paired direction")
    return dict(historical_rust_pass=passed, historical_rust_skip=skipped, external_market=False,
                paired_initial_kept=True, paired_settlement=False)


def live_scores(work, bundle, dot):
    sys.path.insert(0, str(work/"agent"/PORT))
    from native_inference_port import strict_action
    from qualify_identity import head_digest
    from router_math import native_outputs, numerical_head
    for filename, pin in PINS["bundle"].items():
        require(digest((bundle/filename).read_bytes()) == pin, "data mismatch "+filename)
    metadata = {}
    diagnostics = []
    for size in ("0.1B", "0.5B", "1B"):
        parent = PINS["bundle"][f"packed/{size}/manifest.json"]
        with np.load(bundle/"bridge"/(size+".npz"), allow_pickle=False) as bridge, \
             np.load(bundle/"packed"/size/"factors.npz", allow_pickle=False) as factors, \
             np.load(bundle/"corrected"/size/"patch.npz", allow_pickle=False) as patch:
            require(str(bridge["identity"]) == parent == str(patch["parent"]), "parent")
            x = quantize(bridge["keys"])
            rows, d = x.shape
            require(rows == 10 and 0 < d <= 3072, "sample")
            b = quantize(factors["heads.ACT.bias"]).tolist()
            results = {}
            for generation, role in enumerate(("ACT", "fee_ACT"), 1):
                w = quantize(factors["heads.ACT.weight"] if generation == 1 else patch[role])
                # A 3072-wide numerical fixture. Never register it as the port's real six-input model.
                expanded = np.pad(w, ((0, 2), (0, 3072-d)))
                head = numerical_head("offline."+role, parent, 4, expanded.ravel().tolist(), b+[0, Q+1])
                head_id = head_digest(head, generation, parent)
                if generation == 1:
                    require(head_id == head["expected_head_digest"], "generation")
                else:
                    require(head_id != head["expected_head_digest"], "generation binding")
                    head["expected_head_digest"] = head_id
                values = []
                for i, key in enumerate(x):
                    logits, abstain = native_outputs(head, np.pad(key, (0, 3072-d)).tolist())
                    require(abstain and strict_action(logits, abstain, tuple("ABCD")) is None, "mandatory hold")
                    expected = [dot(key, row)+bias*Q for row, bias in zip(w, b, strict=True)]
                    require([truncate(total, Q) for total in expected] == logits, "numerical port")
                    require([raw/(Q*Q) for raw in expected] == bridge[role][i].tolist(), "HIA replay")
                    values.append(logits)
                    diagnostics.append(dict(size=size, generation=generation, index=i, parent=parent,
                                            cell=head_id, uncalibrated=True, abstain=True,
                                            logits_sha256=digest(np.array(logits, "<i8").tobytes())))
                results[role] = dict(head=head_id, rows=len(values), abstentions=rows,
                                     logits_sha256=digest(np.array(values, "<i8").tobytes()))
            metadata[size] = dict(width=d, raw_width_within_projection_limit=d <= 1024, results=results)
    response = invoke("node", Path(__file__).with_name("deny.mjs"),
                      work/"agent/apps/hepta-control-ui/src/agentd_bridge.js",
                      cwd=work, data=json.dumps(diagnostics, allow_nan=False))
    return dict(numeric_adapter=metadata, value_bridge=json.loads(response))


def run(args):
    with tempfile.TemporaryDirectory(prefix="offline-owner-") as tmp:
        root = Path(tmp)
        n = verified_copy(args.sources, root)
        tests = originals(root)
        dot = native(root, args.dot)
        prior = history(root)
        fixture = archived(root, dot)
        old = recorded(root)
        real = live_scores(root, args.bundle, dot)
        require(dot.calls == 304, "dot coverage")
        return dict(pinned_public_files=n, archived_summary=old, archived_fixture=fixture, history=prior,
                    local_controls=tests, offline_probe=real, hia_calls=dot.calls, hia_elf=HIA,
                    numerical_credit=credit.check(root/"agent"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sources", type=Path)
    p.add_argument("bundle", type=Path)
    p.add_argument("--dot", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    text = json.dumps(run(args), sort_keys=True, indent=2, allow_nan=False)+"\n"
    target = BASE/"OFFLINE.json"
    if args.check:
        require(target.read_text() == text, "offline observations changed")
    else:
        target.write_text(text)
    print(text, end="")
