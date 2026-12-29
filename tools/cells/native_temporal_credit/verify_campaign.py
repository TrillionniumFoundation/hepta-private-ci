"""Audit frozen records and actual source bytes, not remote execution attestation."""
from __future__ import annotations
import argparse
import ast
import base64
import hashlib
import io
import json
import statistics
import struct
import zipfile
from datetime import datetime
from pathlib import Path
from cell_v9_oracle import Request, encode, evaluate, flatten_tasks, fraction_reference

NAMES = {0: "frozen", 1: "vector", 2: "diagonal_trace", 3: "raw_error_broadcast", 4: "common_direction"}
REPETITIONS, EPOCHS, CALLS_PER_ARM = 7, 64, 67
TOTAL_CALLS = REPETITIONS * len(NAMES) * CALLS_PER_ARM
PINS = {
    "cell_v9_frozen_tasks.json": ("2cb6afb2f2fad5f3ad120f57f922a96d409412f8ab597959665c2f6038691534", 18085),
    "native_runner.py": ("335f91b48bee05f07419945b8f91d1005a3b7dc812bc4a4647927222a466cc74", 3108),
    "run_campaign.py": ("de984b774b76f970584eb729f2d721e726a2f112c9f76396ab5733e2c8b0331d", 6668),
    "temporal_credit_q16.so": ("c69dc72430e2b78d3b2eb008f02d49b7e52ba60dd8c51d9fa5d4030fa3ec1fdf", 26312),
}
CLOUD_SOURCE_SHA = "01d830707b605be3f3c3d87c024f80fab7e1ffacb10e418679a75e7bc5944e39"
CLOUD_BUNDLE_SHA = "d8772b345a0b90c229bddf23ca033633b7a5b0c3f8e259882a996d9f3d4565c5"
PROTOCOL = {"n_max": 128, "eta_q16": 16384, "epochs": 64, "initial_b_q16": [0, 0]}
COST_SCOPE = "Timed native ABI calls include ctypes/timer overhead, exclude host packing and independent oracle. Seven repetitions of the same tasks are timing replicates, not independent task or training samples."
LEARNING_OWNER = "HIA native forward, eligibility, residual, loss, gradient, projection and parameter update; host copies accepted returned weights to the next request"
BUDGET = "same data, calls and update opportunities; trace-free arms have different actual work"

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)

def exact(actual, expected, label: str) -> None:
    """Reject bool-for-int and other JSON type substitutions as well as values."""
    require(type(actual) is type(expected), f"{label}: type mismatch")
    if isinstance(expected, dict):
        require(set(actual) == set(expected), f"{label}: key mismatch")
        for key in expected:
            exact(actual[key], expected[key], f"{label}.{key}")
    elif isinstance(expected, list):
        require(len(actual) == len(expected), f"{label}: length mismatch")
        for index, value in enumerate(expected):
            exact(actual[index], value, f"{label}[{index}]")
    else:
        require(actual == expected, f"{label}: value mismatch")

def nonnegative_integer(value, label: str) -> int:
    require(type(value) is int and value >= 0, f"{label}: nonnegative integer required")
    return value

def _verify_records(report: dict, fixtures: dict) -> dict:
    """Pure record checks; public verify() additionally measures actual sources."""
    exact(fixtures["protocol"], PROTOCOL, "fixture protocol")
    require(len(fixtures["train"]) == 12 and len(fixtures["heldout"]) == 12, "task count mismatch")
    training, heldout = flatten_tasks(fixtures["train"]), flatten_tasks(fixtures["heldout"])
    require(len(training) == len(heldout) == 96, "batch row count mismatch")
    exact(report["schema"], "hepta.cell.native-temporal-credit.campaign.v1", "schema")
    exact(report["repetitions"], REPETITIONS, "repetitions")
    exact(report["native_call_count"], TOTAL_CALLS, "total call count")
    exact(report["fixture_sha256"], PINS["cell_v9_frozen_tasks.json"][0], "fixture identity")
    exact(report["artifact_sha256"], PINS["temporal_credit_q16.so"][0], "artifact identity")
    exact(report["driver_sha256"], PINS["run_campaign.py"][0], "driver identity")
    exact(report["runner_sha256"], PINS["native_runner.py"][0], "runner identity")
    exact(report["cost_scope"], COST_SCOPE, "cost scope")
    exact(report["learning_owner"], LEARNING_OWNER, "learning owner")
    exact(report["budget"], BUDGET, "budget scope")
    require(type(report["runs"]) is list and len(report["runs"]) == REPETITIONS, "exactly seven runs required")
    require(type(report["summaries"]) is dict and set(report["summaries"]) == set(NAMES.values()), "summary arms mismatch")
    for field in ("started_at_utc", "finished_at_utc"):
        require(type(report[field]) is str, f"{field}: timestamp required")
    started, finished = (datetime.fromisoformat(report[key]) for key in ("started_at_utc", "finished_at_utc"))
    require(started.tzinfo is not None and finished.tzinfo is not None and started <= finished, "invalid timestamp interval")
    require(type(report["host"]) is dict and set(report["host"]) == {"system", "machine", "python"}, "host metadata shape mismatch")
    require(all(type(v) is str and v for v in report["host"].values()), "host metadata value mismatch")
    exact(report["host"]["system"], "Linux", "selected OS")
    exact(report["host"]["machine"], "x86_64", "selected architecture")
    checked, observed_cpu, observed_wall = 0, 0, 0
    samples = {name: [] for name in NAMES.values()}
    reference_summaries = {}
    for repetition, run in enumerate(report["runs"]):
        exact(run["repetition"], repetition, "repetition index")
        order = [(repetition+j) % 5 for j in range(5)]
        exact(run["mode_order"], order, "rotating mode order")
        require(type(run["arms"]) is dict and set(run["arms"]) == set(NAMES.values()), "run arms mismatch")
        # Sorted JSON object keys do not retain execution order: mode_order does.
        for mode in order:
            name, arm = NAMES[mode], run["arms"][NAMES[mode]]
            exact(arm["mode"], mode, f"{name} mode")
            exact(arm["native_call_count"], CALLS_PER_ARM, f"{name} call count")
            exact(arm["training_rows"], 6144, f"{name} training row count")
            require(type(arm["calls"]) is list and len(arm["calls"]) == CALLS_PER_ARM, f"{name}: 67 calls required")
            weights, history, outputs = [0, 0], [], []
            train_cpu = train_wall = 0
            for index, record in enumerate(arm["calls"]):
                if index == 0:
                    kind, call_mode, eta, rows = "heldout_initial", 0, 0, heldout
                elif index <= EPOCHS:
                    kind, call_mode, eta, rows = "train", mode, 16384, training
                elif index == EPOCHS+1:
                    kind, call_mode, eta, rows = "heldout_final", 0, 0, heldout
                else:
                    kind, call_mode, eta, rows = "train_final_diagnostic", 0, 0, training
                exact(record["kind"], kind, f"{name} call {index} kind")
                exact(record["mode"], call_mode, f"{name} call {index} mode")
                exact(record["eta"], eta, f"{name} call {index} eta")
                exact(record["input_weights"], weights, f"{name} call {index} weights")
                request = Request(call_mode, eta, *weights, rows)
                expected = evaluate(request)
                exact(record["output_words"], list(expected), f"{name} call {index} output")
                exact(record["input_sha256"], sha(encode(request)), f"{name} call {index} input identity")
                exact(record["output_sha256"], sha(struct.pack("<14q", *expected)), f"{name} call {index} output identity")
                cpu = nonnegative_integer(record["cpu_ns"], "call cpu cost")
                wall = nonnegative_integer(record["wall_ns"], "call wall cost")
                observed_cpu += cpu
                observed_wall += wall
                outputs.append(expected)
                if kind == "train":
                    weights = list(expected[11:13])
                    train_cpu += cpu
                    train_wall += wall
                    history.append({"epoch": index, "loss_before_q16": expected[8],
                                    "gradient_q16": list(expected[6:8]), "b_after_q16": weights[:]})
                checked += 1
            exact(arm["history"], history, f"{name} history")
            exact(arm["final_b_q16"], weights, f"{name} final weights")
            exact(arm["initial_heldout_loss_q16"], outputs[0][8], f"{name} initial heldout summary")
            exact(arm["final_heldout_loss_q16"], outputs[65][8], f"{name} final heldout summary")
            exact(arm["final_train_loss_q16"], outputs[66][8], f"{name} final train summary")
            exact(arm["training_cpu_ns"], train_cpu, f"{name} training CPU sum")
            exact(arm["training_wall_ns"], train_wall, f"{name} training wall sum")
            samples[name].append(arm)
            if repetition == 0:
                real = fraction_reference(Request(1, 0, *weights, heldout))
                reference_summaries[name] = {"final_b_q16": weights,
                    "native_heldout_loss_q16": outputs[65][8],
                    "exact_real_relaxation_heldout_loss": str(real["loss"]),
                    "exact_real_relaxation_heldout_loss_float": float(real["loss"]),
                    "reference_scope": "mathematical real relaxation at native returned parameters, not native unquantized loss"}
    require(checked == TOTAL_CALLS, "verified scope mismatch")
    for name, arms in samples.items():
        first = arms[0]
        expected_summary = {key: first[key] for key in ("mode", "final_b_q16", "initial_heldout_loss_q16",
                            "final_heldout_loss_q16", "final_train_loss_q16", "training_rows")}
        for metric in ("training_cpu_ns", "training_wall_ns"):
            values = [arm[metric] for arm in arms]
            expected_summary[metric] = {"median": statistics.median(values), "min": min(values),
                                        "max": max(values), "samples": values}
        exact(report["summaries"][name], expected_summary, f"{name} aggregate summary")
    campaign_cpu = nonnegative_integer(report["campaign_cpu_ns"], "campaign CPU cost")
    campaign_wall = nonnegative_integer(report["campaign_wall_ns"], "campaign wall cost")
    require(campaign_cpu >= observed_cpu and campaign_wall >= observed_wall, "campaign costs smaller than disjoint call intervals")
    return {"schema": "hepta.cell.native-temporal-credit.post-audit.v2", "passed": True,
            "native_calls_fully_checked": checked, "summaries": reference_summaries,
            "scope": "frozen identity, full records, protocol, arithmetic and cost aggregation; timing values are recorded observations, not independent measurement or remote execution attestation",
            "oracle_sha256": sha(Path(__file__).with_name("cell_v9_oracle.py").read_bytes())}

def _measure_sources(artifact: Path, fixture_path: Path, directory: Path,
                     cloud_manifest: Path | None, cloud_source: Path | None) -> tuple[dict, dict]:
    paths = {"temporal_credit_q16.so": artifact, "cell_v9_frozen_tasks.json": fixture_path,
             "native_runner.py": directory/"native_runner.py", "run_campaign.py": directory/"run_campaign.py"}
    contents, measured = {}, {}
    for name, path in paths.items():
        data = path.read_bytes()
        expected_sha, expected_size = PINS[name]
        require(sha(data) == expected_sha and len(data) == expected_size, f"actual source identity mismatch: {name}")
        contents[name] = data
        measured[name] = {"sha256": sha(data), "size": len(data), "read_path": str(path.resolve())}
    require(contents["temporal_credit_q16.so"].startswith(b"\x7fELF"), "actual artifact is not ELF")
    receipt = {"schema": "hepta.cell.native-temporal-credit.measured-sources.v1", "files": measured}
    require((cloud_manifest is None) == (cloud_source is None), "cloud source and manifest must be supplied together")
    if cloud_manifest is not None:
        manifest_bytes, source_bytes = cloud_manifest.read_bytes(), cloud_source.read_bytes()
        manifest = json.loads(manifest_bytes)
        require(sha(source_bytes) == CLOUD_SOURCE_SHA, "actual cloud source identity mismatch")
        expected_files = {name: {"sha256": sha(data), "size": len(data)} for name,data in contents.items()}
        exact(manifest["files"], expected_files, "cloud manifest actual files")
        exact(manifest["source_sha256"], sha(source_bytes), "cloud manifest source digest")
        exact(manifest["source_bytes"], len(source_bytes), "cloud manifest source size")
        exact(manifest["bundle_sha256"], CLOUD_BUNDLE_SHA, "frozen cloud bundle identity")
        exact(manifest["artifact_name"], "cell_v9_campaign.json.gz", "cloud result name")
        exact(manifest["network_required"], False, "cloud network policy")
        exact(manifest["scientific_protocol_frozen_before_native_campaign"], True, "frozen cloud protocol")
        assignments = {}
        for statement in ast.parse(source_bytes).body:
            if isinstance(statement, ast.Assign) and len(statement.targets)==1 and isinstance(statement.targets[0],ast.Name):
                name=statement.targets[0].id
                if name in ("BUNDLE","MANIFEST","BUNDLE_SHA256"):
                    require(name not in assignments, "duplicate cloud source binding")
                    assignments[name]=ast.literal_eval(statement.value)
        exact(assignments["MANIFEST"], expected_files, "cloud source manifest literal")
        exact(assignments["BUNDLE_SHA256"], CLOUD_BUNDLE_SHA, "cloud source bundle literal")
        packed=base64.b64decode(assignments["BUNDLE"],validate=True)
        require(sha(packed)==CLOUD_BUNDLE_SHA, "actual cloud archive digest mismatch")
        with zipfile.ZipFile(io.BytesIO(packed)) as archive:
            require(len(archive.namelist())==len(contents) and set(archive.namelist())==set(contents), "cloud archive member mismatch")
            for name,data in contents.items():
                require(archive.read(name)==data, f"actual archived source mismatch: {name}")
        receipt["cloud"] = {"files":expected_files,"bundle_sha256":CLOUD_BUNDLE_SHA,
            "source_sha256":sha(source_bytes),"source_bytes":len(source_bytes),
            "manifest_sha256":sha(manifest_bytes),"source_read_path":str(cloud_source.resolve()),
            "manifest_read_path":str(cloud_manifest.resolve())}
    return json.loads(contents["cell_v9_frozen_tasks.json"]),receipt

def verify(report: dict, fixture_path: Path, artifact: Path, *, directory: Path | None = None,
           cloud_manifest: Path | None = None, cloud_source: Path | None = None) -> dict:
    fixtures,receipt=_measure_sources(artifact,fixture_path,directory or Path(__file__).parent,cloud_manifest,cloud_source)
    is_cloud = "cloud_input_manifest" in report or "cloud_bundle_sha256" in report
    require(is_cloud == ("cloud" in receipt), "cloud report requires actual source and manifest receipt")
    if is_cloud:
        exact(report["cloud_input_manifest"],receipt["cloud"]["files"],"recorded cloud input manifest")
        exact(report["cloud_bundle_sha256"],receipt["cloud"]["bundle_sha256"],"recorded cloud bundle")
    result=_verify_records(report,fixtures)
    result["measured_source_receipt"]=receipt
    result["verifier_sha256"]=sha(Path(__file__).read_bytes())
    return result

def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("--campaign",type=Path,required=True)
    parser.add_argument("--artifact",type=Path,required=True)
    parser.add_argument("--fixtures",type=Path,default=Path(__file__).with_name("cell_v9_frozen_tasks.json"))
    parser.add_argument("--source-directory",type=Path,default=Path(__file__).parent)
    parser.add_argument("--source-manifest",type=Path)
    parser.add_argument("--cloud-source",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    campaign_bytes=args.campaign.read_bytes()
    result=verify(json.loads(campaign_bytes),args.fixtures,args.artifact,directory=args.source_directory,
                  cloud_manifest=args.source_manifest,cloud_source=args.cloud_source)
    result["campaign_sha256"]=sha(campaign_bytes)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result))

if __name__=="__main__": main()
