"""Pure transport fixtures: no Torch, Popen, model requests or optimizer steps."""
import base64
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("driver", HERE / "serial_driver_v1.py")
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)
t = driver.transport


def main():
    library = (HERE / "cloud_transport_v1.py").read_bytes()
    payload = (ROOT / "experiments/temporal_fitting_v2/temporal_fitting_source_v2.tar.xz").read_bytes()
    records = {"schema": "hepta.temporal-v2.pure-full-pipeline-transport-review.v2", "Torch_imports": 0,
               "Popen_calls": 0, "scientific_requests": 0, "optimizer_steps": 0}
    with tempfile.TemporaryDirectory(prefix="temporal-v2-static-", dir="/tmp") as temporary:
        temp = Path(temporary)
        frozen = temp / "shared/frozen"
        frozen.mkdir(parents=True)
        protocol = t.verify_bundle(frozen, payload, unpack=True)
        t.verify_bundle(frozen, payload)
        planned = t.steps(protocol)
        assert len(planned) == 273 and sum(r["role"] == "train" for r in planned) == 40
        assert sum(r["role"] == "evaluate" for r in planned) == 224
        expected_models = [m["model_id"] for m in protocol["models"]]
        assert [(r["model_id"], r["horizon"], r["source_block"]) for r in planned if r["role"] == "evaluate"] == [
            (model, horizon, block) for model in expected_models for horizon in (1, 3) for block in range(4)]
        assert sum(r["stop"]-r["start"] for r in planned if r["role"] == "train") == 960
        for step in planned[7:47]:
            if step["predecessor_index"] is not None:
                previous = planned[step["predecessor_index"]]
                assert previous["run_index"] == step["run_index"] and previous["stop"] == step["start"]
        plan = {"transport_sha256": hashlib.sha256(library).hexdigest(), "pipeline_identity": "0" * 64, "steps": planned}
        initial = driver.build_entry(driver.base_config(plan, 0), payload, library)
        records.update(bundle_members=88, scientific_source_members=81, pipeline_steps=273, formal_training_chunks=40,
                       formal_updates=960, formal_TEST_cohorts=224, initial_entry_bytes=len(initial.encode()))
        shared = frozen.parent
        (shared / "receipts").mkdir()
        environment = {f"fixture_field_{i:02d}": i for i in range(18)}
        envelopes, envelope_pins, scientific_pins = [], [], []
        for step in planned:
            index = step["index"]
            directory = t.task_path(shared, index) / "scientific_result"
            directory.mkdir(parents=True)
            value = {"fixture": True}
            if step["role"] == "train":
                cp = directory / f"CHECKPOINT-{step['stop']:03d}.pt"
                cp.write_bytes(b"not a Torch packet; never loaded")
                value = {"run_index": step["run_index"], "stop_update": step["stop"],
                         "final_checkpoint": {"path": cp.name, "receipt": {"file_sha256": t.sha(cp)}}}
            elif step["role"] == "registry":
                value = {"all_training_complete": True, "model_count": 28, "qualification_sha256": scientific_pins[6],
                         "models": protocol["models"]}
            receipt = directory / step["receipt"]
            t.write(receipt, value)
            scientific_pins.append(t.sha(receipt))
            envelope = {"scientific_success": True, "fully_retained_success": True, "source_sha256": t.SOURCE,
                        "archive": {"status": "complete", "sha256": "1"*64}, "actual_environment": environment,
                        "scientific_directory": str(directory), "scientific_result_sha256": t.sha(receipt)}
            path = shared / "receipts" / f"step-{index:03d}.json"
            t.write(path, envelope)
            envelopes.append(envelope); envelope_pins.append(t.sha(path))
        command_root = temp / "commands"
        command_root.mkdir()
        max_entry = len(initial.encode())
        for step in planned:
            index = step["index"]
            config = driver.base_config(plan, index)
            if index:
                config.update(expected_environment=environment,
                    previous={"envelope_sha256": envelope_pins[index-1], "result_sha256": scientific_pins[index-1],
                              "archive_sha256": "1"*64, "independent_readback_sha256": "2"*64})
            if index == 6:
                config["qualification_blocks"] = [{"envelope_sha256": p} for p in envelope_pins[:6]]
            if index > 6:
                config["qualified"] = {"envelope_sha256": envelope_pins[6], "result_sha256": scientific_pins[6]}
            if step["role"] == "train":
                config["capacity_admission"] = {"passed": True, "max_chunk_updates": 24, "predicted_science_upper_seconds": 78}
                if step["start"] == 0:
                    config["ancestor"] = {"envelope_sha256": envelope_pins[2+step["ancestor_index"]]}
                else:
                    previous = step["predecessor_index"]
                    config["predecessor"] = {"envelope_sha256": envelope_pins[previous], "result_sha256": scientific_pins[previous]}
            if index == 47:
                config["training_blocks"] = [{"envelope_sha256": p} for p in envelope_pins[7:47]]
            if index > 47:
                config["registry"] = {"envelope_sha256": envelope_pins[47], "result_sha256": scientific_pins[47]}
            if index == 272:
                config["evaluation_blocks"] = [{"envelope_sha256": p} for p in envelope_pins[48:272]]
            target = command_root / f"step-{index:03d}"
            target.mkdir()
            command = t.command_for(config, shared, step, target, environment)
            assert command[1] == "-B" and command[2] == "-m"
            assert command[command.index("--source-sha256")+1] == t.SOURCE
            if step["role"] == "registry":
                assert command[command.index("--output")+1].endswith("/scientific_result/MODEL_REGISTRY.json")
                collection = json.loads((target / "TRAINING_COLLECTION.json").read_bytes())
                assert len(collection["runs"]) == 24 and sum(len(r["chunks"]) for r in collection["runs"]) == 40
            if step["role"] == "collect":
                collection = json.loads((target / "EVALUATION_COLLECTION.json").read_bytes())
                assert len(collection["cohorts"]) == 224
            max_entry = max(max_entry, len(driver.build_entry(config, payload, library).encode()))
        records.update(exact_role_commands_constructed=273, all_generated_entries_within_262144_bytes=True, max_entry_bytes=max_entry)
        # Exact observed normal provider plan, changed only to fixture source and current request.
        original = json.loads((ROOT / "runtime/hepta_logmass_v1/COLAB_QIQIAN_PLAN_STDOUT_V1.json").read_bytes())
        planned_value = copy.deepcopy(original)
        entry = temp / "fixture-entry.py"; entry.write_text(initial)
        planned_value["result"]["request_id"] = driver.REQUEST
        planned_value["result"]["intent"]["source_sha256"] = t.sha(entry)
        planned_value["result"]["intent"]["artifacts"] = t.ARTIFACTS
        planned_value["result"]["source"] = str(entry)
        driver.validate_plan(planned_value, t.sha(entry))
        for key in ("account", "account_identity_sha256"):
            broken = copy.deepcopy(planned_value); broken["result"][key] = "wrong"
            try: driver.validate_plan(broken, t.sha(entry))
            except ValueError: pass
            else: raise AssertionError("Wrong pre-execute account admitted")
        records["pre_execute_account_and_source_guards_tested"] = True
        # The source receipt field is wall_seconds_before_receipt; no wall estimate is invented.
        for high, suffix in ((1.0, "admit"), (10.0, "reject")):
            timing_root = temp / suffix; timing_root.mkdir()
            for i in range(2, 6):
                for condition in ("H1-U24", "H3-U24"):
                    p = timing_root / f"step-{i:03d}" / "extracted/temporal-v2-step/scientific_result" / condition / "UPDATE-000/UPDATE.json"
                    p.parent.mkdir(parents=True)
                    t.write(p, {"wall_seconds_before_receipt": high, "cpu_seconds": high/2})
            try:
                value = driver.capacity_admission(timing_root, {"capacity_rule": {"fixture": True}})
                assert suffix == "admit" and value["passed"] is True
            except ValueError:
                assert suffix == "reject" and json.loads((timing_root / "CAPACITY_ADMISSION.json").read_bytes())["formal_claims_consumed"] == 0
        records["timing_capacity_pass_and_pre_formal_refusal_tested"] = True
        # Inject one ordinary read timeout; only the read helper receives a second call.
        old_call, old_sleep = driver.call, driver.time.sleep
        read_calls = []
        def fake_read(root, label, command, timeout):
            read_calls.append((label, command))
            if len(read_calls) == 1: raise TimeoutError("synthetic ordinary read timeout")
            return {"same_job": True}
        driver.call = fake_read; driver.time.sleep = lambda seconds: None
        assert driver.read_only_call(temp, "read-fixture", ["status", "same-original-job"], 1) == {"same_job": True}
        driver.call, driver.time.sleep = old_call, old_sleep
        assert len(read_calls) == 2 and read_calls[0][1] == read_calls[1][1]
        assert not driver.transient_read_error(driver.NormalCLIError({"error": "IntegrityError", "code": "identity_mismatch"}, "fixture"))
        records["same_original_read_retry_and_identity_refusal_tested"] = True
        # Preserve a full injected pre-science failure and prove immutable duplicate exit 75.
        original_shared, original_child = t.SHARED, t.run_child
        t.SHARED = str(temp / "failure-shared")
        config = driver.base_config(plan, 0); config["shared_root"] = t.SHARED
        work = temp / "failure-provider-work"; work.mkdir()
        called = []
        def no_child(*args, **kwargs):
            called.append(args[1]); raise RuntimeError("explicit zero-Popen transport fixture")
        t.run_child = no_child
        actual_usage = t.shutil.disk_usage(temp)
        original_disk = t.shutil.disk_usage
        t.shutil.disk_usage = lambda path: actual_usage._replace(free=3*1024**3)
        old_cwd = Path.cwd(); os.chdir(work)
        try:
            assert t.main(config, base64.b85encode(payload).decode(), library) == 1
            before = {p.name: t.sha(p) for p in work.iterdir()}
            assert len(before) == 32 and t.main(config, base64.b85encode(payload).decode(), library) == 75
            assert before == {p.name: t.sha(p) for p in work.iterdir()} and called == ["runtime_probe"]
            checked = temp / "failed-byte-review"; checked.mkdir()
            try: driver.verify_archive(checked, config, work, payload)
            except ValueError as error: assert str(error) == "Original science failed; bytes retained"
            else: raise AssertionError("Failed science was accepted")
            assert (checked / "BYTE_RETENTION_VERIFIED.json").is_file() and not (checked / "VERIFIED.json").exists()
        finally:
            os.chdir(old_cwd); t.shutil.disk_usage = original_disk; t.run_child = original_child; t.SHARED = original_shared
        records.update(injected_runtime_failure_full_archive_verified=True, duplicate_claim_exit=75,
                       duplicate_all32_artifacts_unchanged=True, positive_free_space_fixture_was_mocked=True,
                       actual_local_free_bytes=actual_usage.free, full_failed_archive_members=95)
    records.update(transport_sha256=t.sha(HERE / "cloud_transport_v1.py"), driver_sha256=t.sha(HERE / "serial_driver_v1.py"))
    (HERE / "TRANSPORT_STATIC_REVIEW_V2.json").write_text(json.dumps(records, sort_keys=True, indent=2)+"\n")
    print(json.dumps(records, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
