"""Execute the real provider through compiled canonical owners and heads.

This qualification deliberately uses separate subprocesses for continuation,
interleaves two durable scopes, and corrupts an acknowledgement only after the
provider has actually committed. No inference output is mocked.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

Q24 = 1 << 24
PROVIDER = "tools.hcsn.direct_programmed_stem_20261227.r2.provider"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--executable", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    database = args.out / "provider.sqlite"
    names = ("native-a", "native-b", "baseline-a", "baseline-b", "fault", "fault-baseline")
    model_identities = {}

    def provider(scope, init=False):
        return [sys.executable, "-m", PROVIDER, "--db", str(database),
                "--scope", scope, "--init" if init else "--bridge"]

    def execute(name, command, payload=None):
        result = subprocess.run(command, cwd=args.repo, input=payload, text=True,
                                capture_output=True, timeout=180)
        (args.out / (name + ".stdout")).write_text(result.stdout)
        (args.out / (name + ".stderr")).write_text(result.stderr)
        if result.returncode:
            raise RuntimeError(name + " failed: " + result.stderr[-2000:])
        value = json.loads(result.stdout)
        (args.out / (name + ".json")).write_text(json.dumps(value, indent=2) + "\n")
        return value

    for scope in names:
        value = execute("init-" + scope, provider(scope, init=True))
        model_identities[scope] = value["model_identity"]
        assert value["generation"] == 1
    assert len(set(model_identities.values())) == 1

    history_a = [[0, int(observation) * Q24, round(0.4 * Q24), Q24,
                  Q24 // 4, 4 * Q24] for observation in [0, 0, 0, 0, 0, 0, 0, 1]]
    history_b = [[0, int(observation) * Q24, round(0.4 * Q24), Q24,
                  Q24 // 4, 4 * Q24] for observation in [1, 1, 1, 1, 1, 1, 1, 1]]

    def native(name, scope, inputs, revision, fault=False):
        command = provider(scope)
        if fault:
            fixture = Path(__file__).resolve().with_name("fault_after_commit.py")
            command = [sys.executable, str(fixture), str(args.out / "fault-actual-response.json")] + command
        config = {"provider_argv": command, "provider_cwd": str(args.repo),
                  "provider_scope": scope, "model_identity": model_identities[scope],
                  "generation": 1, "expected_revision": revision, "request_prefix": name,
                  "inputs_q24": inputs, "expect_indeterminate": fault}
        path = args.out / (name + ".config.json")
        path.write_text(json.dumps(config, indent=2) + "\n")
        return execute(name, [str(args.executable), str(path)])

    # Native owners are recreated at each call; both scopes live in one SQLite
    # file, but only their host-selected scope can be advanced by their driver.
    a1 = native("a-first", "native-a", history_a[:4], 0)
    b1 = native("b-first", "native-b", history_b[:4], 0)
    a2 = native("a-cold", "native-a", history_a[4:], 4)
    b2 = native("b-cold", "native-b", history_b[4:], 4)
    baseline_a = native("a-uninterrupted", "baseline-a", history_a, 0)
    baseline_b = native("b-uninterrupted", "baseline-b", history_b, 0)
    joined_a = a1["rows"] + a2["rows"]
    joined_b = b1["rows"] + b2["rows"]

    def comparable(row):
        return {key: row[key] for key in ("input_q24", "features_q24", "feature_digest", "heads")}

    assert list(map(comparable, joined_a)) == list(map(comparable, baseline_a["rows"]))
    assert list(map(comparable, joined_b)) == list(map(comparable, baseline_b["rows"]))
    assert history_a[-1] == history_b[-1]
    assert joined_a[-1]["features_q24"][0] != joined_b[-1]["features_q24"][0]

    def action(row):
        logits = row["heads"][1]["action_logits_q24"]
        return max(range(len(logits)), key=lambda k: logits[k])

    assert action(joined_a[-1]) != action(joined_b[-1])
    accepted = (a1, b1, a2, b2, baseline_a, baseline_b)
    for run in accepted:
        assert run["attempted_physical_calls"] == run["successful_physical_calls"] == len(run["rows"])
        assert len(run["rejections"]) == 6 * len(run["rows"])
        for row in run["rows"]:
            f = row["features_q24"]
            assert row["all_three_cells_share_same_slice"]
            assert row["heads"][0]["action_logits_q24"] == f[1:3]
            assert row["heads"][1]["action_logits_q24"] == [4 * f[3], 4 * f[4]]
            assert row["heads"][2]["action_logits_q24"] == [4 * f[5]]
            for head in row["heads"]:
                assert head["value_q24"] == 4 * f[5]
                assert head["non_ready_q24"] == Q24 - f[0]

    fault = native("fault-ack", "fault", history_a[:1], 0, fault=True)
    original = json.loads((args.out / "fault-actual-response.json").read_text())
    assert original["provider_revision"] == 1
    assert fault["attempted_physical_calls"] == 1 and fault["successful_physical_calls"] == 0
    assert fault["expected_revision_unchanged"] == 0
    original_request = fault["invocations"][0]["request"]
    replay = execute("fault-original-reconciliation", provider("fault"), json.dumps(original_request) + "\n")
    assert replay == original
    continued = native("fault-next", "fault", history_a[1:2], 1)
    fault_baseline = native("fault-uninterrupted", "fault-baseline", history_a[:2], 0)
    assert comparable(continued["rows"][0]) == comparable(fault_baseline["rows"][1])

    summary = {"schema": "hcsn.canonical-bridge-integration.v1", "passed": True,
               "model_identity": next(iter(model_identities.values())), "generation": 1,
               "canonical_roles": ["Predictor", "Decision", "Value"],
               "normal_verified_invocations": sum(len(r["rows"]) for r in accepted) + 3,
               "owner_and_head_rejections": sum(len(r["rejections"]) for r in accepted) + 18,
               "all_accepted_cells_share_one_feature_slice": True,
               "two_interleaved_scopes_equal_independent_baselines": True,
               "cold_native_owner_continuation_exact": True,
               "same_current_input_different_history": {
                   "input_q24": history_a[-1],
                   "a_features_q24": joined_a[-1]["features_q24"],
                   "b_features_q24": joined_b[-1]["features_q24"],
                   "a_action": action(joined_a[-1]), "b_action": action(joined_b[-1])},
               "committed_ack_fault": {"physical_calls": 1, "second_dispatch_refused": True,
                                       "original_response_replayed_exactly": True,
                                       "subsequent_state_equals_single_commit_reference": True},
               "production_adoption": False, "server_caller_authentication": False,
               "cell_owner_journal_integrated": False,
               "executable_sha256": hashlib.sha256(args.executable.read_bytes()).hexdigest()}
    (args.out / "QUALIFICATION.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
