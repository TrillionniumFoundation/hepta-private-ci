"""ROOT-only metadata binding; no scientific imports, process start or ref write."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback

TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-lp-endpoints-v1"
CONTROL = "/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-lp-endpoints-control-v1"
LP_ROOT = "/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-signed-kappa-lp-data-v1/work/actual_one"
INPUT_TEMPLATE_SHA = "15abfb25ef75944b4052af46c54d4f01b4d898f358def40ff63e6a7e9fdb0c62"
PROCESS_TEMPLATE_SHA = "ba487b5bdf6b9af84496188220d594e5d7ce53a44b6824b421bbe8e9ad252aed"
LP_SOURCE_SHA = "96376d1ccccb13bb4b0c788de8823f15c335acf6c22ea5195fe6a4062a747474"
LP_INPUT_SHA = "777d786718e6afb7d5a2f70f547d30af21d24356347c3ff178b5c73a6b2ca9f9"
NAMES = ("ADMISSION.json", "LP_SYSTEM.json", "NUMERICAL.json", "CERTIFICATE.json",
         "COEFFICIENTS.f64le", "RESULT.json", "RUNTIME.json", "ARTIFACT_MANIFEST.json")
START = time.monotonic()
READS, OUTPUTS = {}, []
OUTPUT, CHECKS = None, 0


def need(ok, why):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(why)
    if time.monotonic()-START > 12:
        raise TimeoutError("fixed metadata wall budget")


def alarm(_signum, _frame):
    raise TimeoutError("fixed metadata signal limit")


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()}


def unique(items):
    value = {}
    for key, item in items:
        need(key not in value, "duplicate JSON key")
        value[key] = item
    return value


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def canonical(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=True, allow_nan=False)+"\n").encode("ascii")


def read(path, cap, expected=None, track=True):
    p = Path(path)
    need(p.is_absolute() and p.resolve() == p, "canonical nonsymlink input")
    with p.open("rb") as handle:
        before = os.fstat(handle.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded regular input")
        body = handle.read(cap+1)
        after = os.fstat(handle.fileno())
    stamp = lambda v: (v.st_dev, v.st_ino, v.st_size, v.st_mtime_ns, v.st_ctime_ns)
    need(stamp(before) == stamp(after) == stamp(os.lstat(p)) and len(body) == before.st_size,
         "stable complete read")
    pin = digest(body)
    if expected is not None:
        need(pin["sha256"] == expected, "full expected SHA256")
    if track:
        previous = READS.setdefault(str(p), dict(pin, cap=cap))
        need(previous == dict(pin, cap=cap), "one immutable path identity")
    return body


def write(name, value):
    body = canonical(value)
    need(len(body) <= 131072 and sum(v["bytes"] for v in OUTPUTS)+len(body) <= 1 << 20,
         "bounded metadata publication")
    with (OUTPUT/name).open("xb") as handle:
        handle.write(body)
        handle.flush()
        os.fsync(handle.fileno())
    pin = dict(name=name, **digest(body))
    OUTPUTS.append(pin)
    return pin


def main():
    global OUTPUT
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-template", required=True)
    parser.add_argument("--process-template", required=True)
    parser.add_argument("--lp-terminal", required=True)
    parser.add_argument("--lp-terminal-sha256", required=True)
    parser.add_argument("--lp-job-id", required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGXCPU, alarm)
    signal.setitimer(signal.ITIMER_REAL, 12)
    try:
        template_raw = read(args.input_template, 65536, INPUT_TEMPLATE_SHA)
        process_raw = read(args.process_template, 65536, PROCESS_TEMPLATE_SHA)
        cfg, process = parse(template_raw), parse(process_raw)
        need(cfg["task_root"] == process["task_root"] == TASK
             and cfg["binding_state"] == "TEMPLATE_PENDING_ACTUAL_LP_8FILES_AND_ORIGINAL_TERMINAL"
             and process["request"] is None, "fixed unexecuted templates")
        terminal_raw = read(args.lp_terminal, 65536, args.lp_terminal_sha256)
        wrapper = parse(terminal_raw)
        need(wrapper["isError"] is False and wrapper["structuredContent"] is None
             and len(wrapper["content"]) == 1 and wrapper["content"][0]["type"] == "text",
             "whole original H terminal observation")
        terminal = parse(wrapper["content"][0]["text"].encode("utf-8"))
        need(terminal["job_id"] == args.lp_job_id and terminal["exit_code"] == 0
             and terminal["state"] == "succeeded" and terminal["terminal_publication_confirmed"] is True
             and terminal["output_complete"] is True and terminal["output_durable"] is True
             and terminal["cancelled"] is False and terminal["timed_out"] is False
             and terminal["automatic_retry"] is False
             and terminal["log_truncated"] == {"stdout": False, "stderr": False},
             "actual normal LP process; no inferred or replaced terminal")
        bodies = {name: read(str(Path(LP_ROOT)/name), 1 << 20) for name in NAMES}
        need(sum(map(len, bodies.values())) <= 4 << 20, "whole original LP publication cap")
        saved = {name: parse(raw) for name, raw in bodies.items() if name.endswith(".json")}
        manifest = saved["ARTIFACT_MANIFEST.json"]
        need(manifest["schema"] == "single-highs-ds-signed-kappa-data-lp.v1.manifest"
             and manifest["publication_complete"] is True
             and manifest["data_status"] == "COMPLETE_SINGLE_LP_WITH_EXACT_MODEL_WITNESSES",
             "completed candidate LP; no-candidate does not authorize generation")
        items = {row["name"]: row for row in manifest["files"]}
        need(len(manifest["files"]) == len(items) == 7 and set(items) == set(NAMES)-{"ARTIFACT_MANIFEST.json"},
             "complete seven payloads plus manifest")
        for name in NAMES[:-1]:
            pin = digest(bodies[name])
            need(all(items[name][key] == value for key, value in pin.items()), "LP manifest full byte identity")
        admission, result, numerical = (saved[name] for name in ("ADMISSION.json", "RESULT.json", "NUMERICAL.json"))
        need(admission["normal"] is True and admission["input_sha256"] == LP_INPUT_SHA
             and admission["source"]["sha256"] == LP_SOURCE_SHA, "same frozen LP data task")
        need(result["data_task_normal"] is True and result["fixed_menu_completed"] is True
             and result["input_postimages_match"] is True and result["numerical_candidate_available"] is True
             and result["solver_status"] == 0 and result["solver_success"] is True
             and result["option_forwarding_admission_pass"] is True,
             "eligible candidate, no replacement with an anchor")
        need(numerical["solver_calls"] == 1 and numerical["eligible_finite_numerical_primal"] is True
             and saved["CERTIFICATE.json"]["coefficient_file_available"] is True
             and len(bodies["COEFFICIENTS.f64le"]) == 384, "one actual coefficient artifact")
        for name, raw in bodies.items():
            row = cfg["lp_publication"][name]
            need(row["path"] == TASK+"/inputs/lp/"+name and row["origin_path"] == LP_ROOT+"/"+name
                 and row["bytes"] is row["sha256"] is row["git_blob"] is None,
                 "only declared pending LP pins may be bound")
            row.update(digest(raw))
        observation = cfg["lp_external_observation"]
        need(observation["path"] == TASK+"/inputs/LP_EXECUTION_STATUS.original.json"
             and observation["bytes"] is observation["sha256"] is observation["git_blob"] is observation["origin_path"] is None,
             "only declared pending terminal pin may be filled")
        observation.update(digest(terminal_raw), origin_path=str(Path(args.lp_terminal)))
        cfg["binding_state"] = "CONCRETE_ROOT_RECEIVED_LP_PINS"
        concrete_pin = digest(canonical(cfg))
        process["binding_state"] = "CONCRETE_ROOT_RECEIVED_LP_PINS_PENDING_EXCLUSIVE_STAGE"
        process["pending_only"] = []
        process["input"] = dict(path=TASK+"/INPUT.json", **concrete_pin)
        request = json.loads(json.dumps(process["scientific_request_template"]))
        marker = "__CONCRETE_INPUT_SHA256__"
        need(sum(marker in word for word in request["args"]) == 2, "two exact request hash locations")
        request["args"] = [word.replace(marker, concrete_pin["sha256"]) for word in request["args"]]
        process["request"] = request
        process["original_normal_LP_execution"] = {
            "job_id": args.lp_job_id, "observation": observation,
            "actual_manifest": digest(bodies["ARTIFACT_MANIFEST.json"]),
            "recorded_original_terminal_fields_checked": True,
            "new_external_status_query_performed": False}
        for path, pin in list(READS.items()):
            read(path, pin["cap"], pin["sha256"], track=False)
        need(2*sum(row["bytes"] for row in READS.values()) <= 10 << 20, "two-pass metadata input cap")
        out = Path(CONTROL)/"bound_contract"
        need(out.parent.is_dir() and out.parent.resolve() == out.parent and not out.exists(),
             "new exclusive metadata output; science root not modified")
        out.mkdir()
        OUTPUT = out
        input_pin = write("INPUT.json", cfg)
        need(all(input_pin[key] == concrete_pin[key] for key in concrete_pin), "constructed input postimage")
        process_pin = write("PROCESS.json", process)
        receipt = {"schema": "ROOT-LP-endpoint-contract-byte-binding.v1", "normal": True,
            "input": input_pin, "process": process_pin, "LP_original_job_id": args.lp_job_id,
            "all_input_postimages_match": True, "scientific_source_imports": 0, "AST_or_compile": 0,
            "models": 0, "codecs": 0, "VJP": 0, "solver": 0,
            "exact_LP_or_neural_certificates_recomputed": False,
            "normal_original_observation_and_whole_bytes_only": True,
            "source_input_templates": {"INPUT_TEMPLATE": digest(template_raw), "PROCESS_TEMPLATE": digest(process_raw)},
            "read_pins": READS, "checks_before_receipt": CHECKS,
            "new_scientific_request_executed": False, "actual_science_root_touched": False}
        write("BINDING_RECEIPT.json", receipt)
        write("ARTIFACT_MANIFEST.json", {"schema": "ROOT-LP-endpoint-contract-binding-manifest.v1",
              "normal": True, "files": list(OUTPUTS), "scientific_source_execution": False})
        print(canonical({"normal": True, "output_root": str(out), "files": len(OUTPUTS),
                         "new_science_executions": 0, "checks": CHECKS}).decode("ascii"), end="")
        return 0
    except Exception as error:
        print(canonical({"normal": False, "status": "INCOMPLETE_METADATA_BINDING",
            "error_type": type(error).__name__, "error": str(error),
            "traceback": traceback.format_exc(limit=8), "created_files": OUTPUTS,
            "new_science_executions": 0, "no_generation_authorization": True}).decode("ascii"), end="")
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == "__main__":
    sys.exit(main())
