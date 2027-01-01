"""Frozen finite-session qualification; retain every failed attempt and cost."""
import argparse
import copy
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import threading
import time
import traceback
import zipfile

import numpy as np
import torch
from tools.hcsn.direct_stem_20261227.program import build
from tools.hcsn.direct_stem_20261227.head_patch import save_candidate
from tools.hcsn.direct_stem_20261227.qualification_reference import protected_head_candidate
from tools.hcsn.direct_stem_20261227.session_replay_v1_2 import configure, checked_source_pins
from .session_v2 import HERE, WORK, LocalSession, encoded, read_json, sha, sources

PROTOCOL = json.loads((HERE / "PROTOCOL.json").read_text())
IDENTIFIERS = dict(session_id="edited-session-20261228", encoder_id="numeric32-pcg64-v1",
                   preprocess_id="identity-f32-box-v1", projection_id="full-native-hidden-v1",
                   generation=PROTOCOL["generation_before"])


def write(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def signature(session):
    state = session.inspect()
    hashlib_state = sha(encoded([state["binding"], state["cursor"],
                sha(state["b"].tobytes()), sha(state["ready"].tobytes())]))
    pieces = [hashlib_state]
    for parameter in session._model.parameters():
        raw = parameter.detach().numpy().tobytes()
        WORK["qualification_parameter_inspection_bytes"] += len(raw)
        pieces.append(sha(raw))
    return sha(encoded(pieces))


def worker(args):
    configure()
    output = Path(args.output)
    output.mkdir(exist_ok=False)
    begin, cpu = time.perf_counter(), time.process_time()
    report = dict(schema="hepta.hcsn.edited-session.qualification.v1", stage=args.worker, runtime_version=2,
                  pid=os.getpid(), source=sources(), checks=[], status="running")

    def check(name, passed, **details):
        report["checks"].append(dict(name=name, passed=bool(passed), **details))
        write(output / "REPORT.json", report)
        if not passed:
            raise RuntimeError("qualification failed: " + name)

    def reject(name, function, session=None, types=(ValueError,)):
        before = signature(session) if session is not None else None
        try:
            function()
        except types as error:
            check(name, session is None or signature(session) == before,
                  rejected=True, reason=type(error).__name__ + ": " + str(error))
        else:
            check(name, False, rejected=False)

    def same(name, actual, reference):
        check(name, actual.dtype == reference.dtype and actual.shape == reference.shape
              and actual.tobytes() == reference.tobytes(),
              maximum_absolute_error=float(np.max(np.abs(actual.astype(float)-reference.astype(float)))))

    try:
        if args.worker == "baseline":
            values = np.random.Generator(np.random.PCG64(PROTOCOL["seed"])).uniform(
                *PROTOCOL["input_range"], size=PROTOCOL["input_shape"]).astype(np.float32)
            session = LocalSession(args.model, **IDENTIFIERS)
            prefix = session.advance(values[:, :3])
            suffix = session.advance(values[:, 3:])
            full = {key: np.concatenate((prefix[key], suffix[key]), axis=1)
                    for key in suffix if key not in ("b", "ready")}
            full.update(b=suffix["b"], ready=suffix["ready"], prefix_b=prefix["b"], prefix_ready=prefix["ready"], inputs=values)
            np.savez(output / "BASELINE.npz", **full)
            head = session._model.heads[PROTOCOL["head"]]
            candidate = protected_head_candidate(head.weight.detach().numpy(), head.bias.detach().numpy(),
                full["hidden"][0, PROTOCOL["anchor_hidden_indices"]],
                full["hidden"][0, PROTOCOL["edit_hidden_index"]], PROTOCOL["requested_delta"])
            check("finite_anchor_patch_is_feasible", candidate["accepted"],
                  anchor_shifts=candidate["actual_anchor_shifts"].tolist(),
                  actual_delta=candidate["actual_new_shift"], rank=candidate["rank"])
            patch = output / "patch"
            patch.mkdir()
            save_candidate(patch, PROTOCOL["head"], candidate,
                           session.load_receipt["manifest_sha256"], checked_source_pins())
            report["checkpoint"] = {k: session.load_receipt[k] for k in
                ("manifest_sha256", "preset", "assigned_scalars", "artifact_all_bytes_verified")}
            report["binding"] = session.inspect()["binding"]
        elif args.worker == "adopt":
            with np.load(Path(args.baseline) / "BASELINE.npz", allow_pickle=False) as file:
                baseline = {key: file[key].copy() for key in file.files}
            values = baseline["inputs"]
            patch = Path(args.baseline) / "patch"
            session = LocalSession(args.model, **IDENTIFIERS)
            expected = session.inspect()["binding"]
            session.advance(values[:, :2])
            stale = session.prepare(patch, output / "stale", expected_binding=expected)
            session.advance(values[:, 2:3])
            reject("inference_invalidates_prepared_cursor", lambda: session.adopt(stale), session)
            before = session.inspect()
            same("actual_prefix_boundary_matches_baseline", before["b"], baseline["prefix_b"])
            same("actual_prefix_ready_matches_baseline", before["ready"], baseline["prefix_ready"])
            changes = {"base_manifest_sha256": "0"*64, "consumer_source_sha256": "0"*64,
                "generation": 6, "encoder_id": "wrong-encoder", "preprocess_id": "wrong-preprocess",
                "projection_id": "wrong-projection", "session_id": "wrong-session"}
            for field, value in changes.items():
                wrong = copy.deepcopy(expected)
                wrong[field] = value
                reject("wrong_"+field, lambda wrong=wrong, field=field: session.prepare(
                    patch, output / ("wrong_"+field), expected_binding=wrong), session)
            wrong = copy.deepcopy(expected)
            wrong["numerical_profile"]["scan_mode"] = "parallel"
            reject("wrong_profile", lambda: session.prepare(patch, output / "wrong_profile", expected_binding=wrong), session)
            prior_flag = torch.backends.mkldnn.enabled
            torch.backends.mkldnn.enabled = not prior_flag
            reject("actual_numerical_profile_mutation", lambda: session.prepare(patch, output / "actual_profile", expected_binding=expected), session)
            torch.backends.mkldnn.enabled = prior_flag
            with torch.no_grad():
                original = session._model.blocks[0].drive.weight[0, 0].clone()
                session._model.blocks[0].drive.weight[0, 0].add_(.01)
            reject("actual_body_mutation", lambda: session.prepare(patch, output / "body", expected_binding=expected), session)
            with torch.no_grad():
                session._model.blocks[0].drive.weight[0, 0].copy_(original)
            scale = session._model.blocks[0].residual_scale
            session._model.blocks[0].residual_scale = scale * 2
            reject("actual_execution_attribute_mutation", lambda: session.prepare(patch, output / "attribute", expected_binding=expected), session)
            session._model.blocks[0].residual_scale = scale
            bad = output / "bad_source_patch"
            shutil.copytree(patch, bad)
            raw = bytearray((bad / "head_edit.npz").read_bytes())
            raw[100] ^= 1
            (bad / "head_edit.npz").write_bytes(raw)
            reject("bad_patch_payload", lambda: session.prepare(bad, output / "bad_patch_candidate", expected_binding=expected), session)
            tampered = session.prepare(patch, output / "tampered_patch", expected_binding=expected)
            raw = bytearray((tampered.directory / "head_edit.npz").read_bytes())
            raw[-1] ^= 1
            (tampered.directory / "head_edit.npz").write_bytes(raw)
            reject("prepared_patch_mutation", lambda: session.adopt(tampered), session)
            mutated = session.prepare(patch, output / "mutated_candidate", expected_binding=expected)
            with torch.no_grad():
                mutated.model.heads["ACT"].bias[0].add_(.01)
            reject("prepared_model_mutation", lambda: session.adopt(mutated), session)
            occupied = session.prepare(patch, output / "occupied", expected_binding=expected)
            (occupied.directory / "ADOPTED.json").write_text("existing marker")
            reject("publication_conflict", lambda: session.adopt(occupied), session, (FileExistsError,))
            candidates = [session.prepare(patch, output / ("race_"+str(i)), expected_binding=expected) for i in range(2)]
            barrier, outcomes = threading.Barrier(2), []
            def competing(index):
                barrier.wait()
                try:
                    outcomes.append(dict(index=index, receipt=session.adopt(candidates[index])))
                except ValueError as error:
                    outcomes.append(dict(index=index, rejected=str(error)))
            threads = [threading.Thread(target=competing, args=(i,)) for i in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            winners = [item for item in outcomes if "receipt" in item]
            check("exactly_one_concurrent_adoption", len(outcomes) == 2 and len(winners) == 1, outcomes=outcomes)
            winner = winners[0]
            adopted = candidates[winner["index"]]
            after = session.inspect()
            same("adoption_preserves_boundary_bytes", after["b"], before["b"])
            same("adoption_preserves_ready_bytes", after["ready"], before["ready"])
            check("adoption_advances_only_generation", after["cursor"] == 3 and after["binding"]["generation"] == 8)
            reject("replayed_adoption", lambda: session.adopt(adopted), session)
            reject("old_generation_after_adoption", lambda: session.prepare(patch, output / "old_generation", expected_binding=expected), session)
            report["adopted_directory"] = str(adopted.directory.resolve())
            report["marker_sha256"] = winner["receipt"]["marker_sha256"]
            report["binding"] = after["binding"]
            report["cursor_at_adoption"] = after["cursor"]
            with torch.inference_mode():
                actual_anchor = session._model.heads["ACT"](torch.from_numpy(baseline["hidden"][:, [0, 1]].copy())).numpy()
            WORK["isolated_head_forward_calls"] += 1
            anchor_error = float(np.max(np.abs(actual_anchor - baseline["head.ACT"][:, [0, 1]])))
            check("actual_finite_anchor_retention", anchor_error <= PROTOCOL["finite_anchor_absolute_tolerance"], maximum_absolute_error=anchor_error)
            suffix = session.advance(values[:, 3:])
            for key, value in suffix.items():
                if key == "head.ACT":
                    same("unedited_ACT_coordinates", value[:, :, 1:], baseline[key][:, 3:, 1:])
                else:
                    same("same_body_"+key, value, baseline[key] if key in ("b", "ready") else baseline[key][:, 3:])
            delta = float(suffix["head.ACT"][0, 0, 0] - baseline["head.ACT"][0, 3, 0])
            check("actual_requested_output_change", abs(delta-PROTOCOL["requested_delta"]) <= PROTOCOL["requested_delta_absolute_tolerance"], actual_delta=delta)
            np.savez(output / "SUFFIX.npz", **suffix)
        else:
            adoption = read_json(Path(args.adoption) / "REPORT.json")
            directory = Path(adoption["adopted_directory"])
            kwargs = dict(expected_marker_sha256=adoption["marker_sha256"], expected_binding=adoption["binding"], expected_next_event_index=3)
            reject("unadopted_directory", lambda: LocalSession.resume(args.model, Path(args.adoption) / "stale", **kwargs), types=(FileNotFoundError,))
            wrong = dict(kwargs, expected_next_event_index=4)
            reject("wrong_resume_cursor", lambda: LocalSession.resume(args.model, directory, **wrong))
            corrupt = output / "corrupt_snapshot"
            shutil.copytree(directory, corrupt)
            raw = bytearray((corrupt / "state.npz").read_bytes())
            raw[len(raw)//2] ^= 1
            (corrupt / "state.npz").write_bytes(raw)
            reject("corrupt_snapshot", lambda: LocalSession.resume(args.model, corrupt, **kwargs), types=(ValueError, zipfile.BadZipFile))
            session = LocalSession.resume(args.model, directory, **kwargs)
            check("fresh_process_and_edited_generation", os.getpid() != adoption["pid"] and session.inspect()["binding"] == adoption["binding"])
            with np.load(Path(args.baseline) / "BASELINE.npz", allow_pickle=False) as file:
                values = file["inputs"].copy()
            suffix = session.advance(values[:, 3:])
            with np.load(Path(args.adoption) / "SUFFIX.npz", allow_pickle=False) as file:
                for key in suffix:
                    same("cold_resume_"+key, suffix[key], file[key])
            np.savez(output / "SUFFIX.npz", **suffix)
            from .readback_checks_v2 import qualify_readback
            qualify_readback(args.model, directory, kwargs, output, session, check)
        report["session_ledger"] = session.inspect()["ledger"]
        check("source_unchanged", report["source"] == sources())
        report["status"] = "passed"
    except Exception:
        report["status"] = "failed"
        report["exception"] = traceback.format_exc()
    report.update(work=dict(WORK), wall_seconds=time.perf_counter()-begin,
        cpu_seconds=time.process_time()-cpu, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    write(output / "REPORT.json", report)
    print(json.dumps(dict(stage=args.worker, runtime_version=2, status=report["status"], checks=len(report["checks"]))))
    return report["status"] == "passed"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--model")
    parser.add_argument("--worker", choices=("baseline", "adopt", "resume"))
    parser.add_argument("--baseline")
    parser.add_argument("--adoption")
    args = parser.parse_args()
    if args.worker:
        raise SystemExit(0 if worker(args) else 1)
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    begin = time.perf_counter()
    report = dict(schema="hepta.hcsn.edited-session.execution.v1", protocol=PROTOCOL, runtime_version=2,
        source={p.name: sha(p.read_bytes()) for p in HERE.iterdir() if p.suffix in (".py", ".json")},
        stages=[], status="running", model_source="existing read-only checkpoint" if args.model else "new smoke checkpoint")
    write(output / "EXECUTION.json", report)
    try:
        snapshot = output / "source"
        snapshot.mkdir()
        for name in report["source"]:
            shutil.copyfile(HERE / name, snapshot / name)
        model = Path(args.model).resolve() if args.model else output / "checkpoint"
        if not args.model:
            started = time.perf_counter()
            manifest = build("smoke", model)
            report["construction"] = dict(seconds=time.perf_counter()-started, counts=manifest["counts"])
        for stage in ("baseline", "adopt", "resume"):
            command = [sys.executable, "-m", "tools.hcsn.editing_continuation_20261228.qualify_v2",
                "--worker", stage, "--model", str(model), "--output", str(output / stage),
                "--baseline", str(output / "baseline"), "--adoption", str(output / "adopt")]
            started = time.perf_counter()
            result = subprocess.run(command, capture_output=True, text=True, timeout=1800)
            (output / (stage+".stdout")).write_text(result.stdout)
            (output / (stage+".stderr")).write_text(result.stderr)
            report["stages"].append(dict(stage=stage, returncode=result.returncode, external_wall_seconds=time.perf_counter()-started))
            write(output / "EXECUTION.json", report)
            if result.returncode:
                raise RuntimeError("stage failed: " + stage)
        report["status"] = "passed"
    except Exception:
        report["status"] = "failed"
        report["exception"] = traceback.format_exc()
    report["wall_seconds"] = time.perf_counter()-begin
    report["source_unchanged"] = report["source"] == {p.name: sha(p.read_bytes()) for p in HERE.iterdir() if p.suffix in (".py", ".json")}
    write(output / "EXECUTION.json", report)
    print(json.dumps(dict(status=report["status"], wall_seconds=report["wall_seconds"], source_unchanged=report["source_unchanged"])))
    raise SystemExit(0 if report["status"] == "passed" and report["source_unchanged"] else 1)


if __name__ == "__main__":
    main()
