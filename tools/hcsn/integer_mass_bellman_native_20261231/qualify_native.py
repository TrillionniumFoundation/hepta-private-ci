"""Fixed finite native qualification; retained references are never rerun."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import time
from . import adapter, raw, layout as L

PLAN_SHA = "ba0358212935051a4c4f129ce0390ff5411aaf47b39cde334755ec44b5cb174f"
PYTHON = "3.14.4"
HOST_MACHINE = "x86_64"


def read(path):
    return json.loads(Path(path).read_bytes())


def files_under(root):
    result = {}
    for path in sorted(Path(root).rglob("*")):
        if path.is_symlink():
            raise ValueError("no symlink in frozen inputs")
        if path.is_file():
            result[str(path.relative_to(root))] = adapter.identity(path.read_bytes())
    return result


def verify_files(root, manifest):
    for name, expected in manifest.items():
        rel = Path(name)
        path = root/rel
        if rel.is_absolute() or ".." in rel.parts or path.is_symlink():
            raise ValueError("unsafe frozen member")
        if adapter.identity(path.read_bytes()) != expected:
            raise ValueError("frozen member differs: "+name)


def copy_file(source, destination):
    adapter.write_bytes(destination, Path(source).read_bytes())


def prepare(plan, output):
    plan = Path(plan).resolve(strict=True)
    if adapter.identity((plan/"PROTOCOL.json").read_bytes())["sha256"] != PLAN_SHA:
        raise ValueError("reviewed input protocol differs")
    frozen = read(plan/"FROZEN.json")
    verify_files(plan, frozen)
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    for name in frozen:
        copy_file(plan/name, output/"plan"/name)
    copy_file(plan/"FROZEN.json", output/"plan/FROZEN.json")
    source_root = Path(__file__).parent
    for path in sorted(source_root.iterdir()):
        if path.is_file() and path.suffix in (".py", ".md", ".hepta"):
            copy_file(path, output/"source/tools/hcsn/integer_mass_bellman_native_20261231"/path.name)
    compiler = source_root.parent/"integer_mass_bellman_20261231/compiler.py"
    copy_file(compiler, output/"source/tools/hcsn/integer_mass_bellman_20261231/compiler.py")
    schedule = read(output/"plan/SCHEDULE.json")
    rejected = {x["name"]: x for x in read(output/"plan/REJECTIONS.json")}
    admission = []
    first = schedule[0]
    candidates = [(first["config"], first["query"], "OUTPUT_TEMPLATE.bmo", 0, "retained-horizon-zero")]
    for name in ("config-magic", "emission"):
        row = rejected[name]
        candidates.append((row["buffers"]["config"]["path"], row["buffers"]["query"]["path"],
            row["buffers"]["output"]["path"], row["expected_status"], name))
    for c, q, b, code, name in candidates:
        admission.append(dict(name=name, expected_status=code, config=c, query=q, before=b,
            config_identity=adapter.identity((output/"plan"/c).read_bytes()),
            query_identity=adapter.identity((output/"plan"/q).read_bytes()),
            before_identity=adapter.identity((output/"plan"/b).read_bytes())))
    adapter.save(output/"ADMISSION.json", admission)
    source_manifest = files_under(output/"source")
    runtime_binding = dict(schema="hepta.integer-mass-bellman-native-runtime.v1",
        source_manifest=source_manifest, hepta_pin=adapter.PIN, image=adapter.IMAGE,
        installation=adapter.INSTALLATION, python=PYTHON, host_machine=HOST_MACHINE,
        abi="BMC1/BMI1/BMO1", score_limbs=176, mass_limbs=132,
        query_arithmetic="integer HIA only; no division, floating point, Fraction, or Q30 projection")
    runtime = adapter.identity(adapter.canonical(runtime_binding))["sha256"]
    protocol = dict(schema="hepta.integer-mass-bellman-native-qualification.v1",
        status="frozen-before-numerical-execution", reviewed_input_protocol_sha256=PLAN_SHA,
        runtime_binding=runtime_binding, runtime_identity=runtime,
        original_hia_source_sha256=adapter.SOURCE_SHA, expected_image=adapter.IMAGE,
        original_retained_reference_blob="422178198df9800b30bc7ebaa3360c66b05817af",
        budgets=dict(retained_owned=480, closed_form_width_owned=8, rejection_owned=32,
            total_owned=520, build_admission_cases=3, build_admission_baseline_calls=3,
            build_admission_candidate_calls=3, total_native_calls=526,
            warmup=0, repetitions=1, max_build_attempts=1, max_run_attempts=1,
            max_owned_attempts_per_key=1, new_reference_query_calls=0, new_natural_samples=0),
        admission=admission, ordering=["480 retained fixed queries", "8 closed form width cases", "32 rejection cases"],
        stop_rule="stop on first mismatch, incomplete receipt, I/O failure, status 15, trap, or uncertain outcome; never replay an unknown invocation",
        execution_policy=dict(root_home_relative=".cache/ib56618", output_relative="r", temporary_relative="r/tmp", shared_environment_modified=False),
        persistence="independent configured host directory; fsync input, intent, actual receipt, returned buffers, completion, and per-case comparison; no overwrite",
        status_contract=dict(success=0, whole_output_unchanged=[10,11],
            overflow=dict(status=15, commit=0, staged_output_may_change=True)),
        scope="K1, two terminal actions, h<=3, exact unquantized authored integer Bellman; no stored-F32 alpha equivalence or foundation task-quality claim",
        compile_preflight=dict(source_sha256=adapter.SOURCE_SHA, image=adapter.IMAGE,
            native_calls=0, actual_result_sha256="df33ed1dbda3e541b28f6b38aac3bbc5cb9afdc2ef0eb3f52308f2449d6ce11e"))
    adapter.save(output/"PROTOCOL.json", protocol)
    adapter.save(output/"FROZEN.json", files_under(output))
    answer = dict(protocol_sha256=adapter.identity((output/"PROTOCOL.json").read_bytes())["sha256"],
        runtime_identity=runtime, output=str(output), frozen_members=len(read(output/"FROZEN.json")),
        native_calls=0, new_reference_query_calls=0)
    print(json.dumps(answer), flush=True)


def fraction(text):
    if type(text) is not str:
        raise ValueError("retained rational string required")
    parts = text.split("/")
    if len(parts) not in (1,2):
        raise ValueError("invalid retained rational")
    n = int(parts[0])
    d = int(parts[1]) if len(parts) == 2 else 1
    if d <= 0:
        raise ValueError("positive retained denominator required")
    return n, d


def compared(parsed, expected, kind):
    answer = parsed["answer"]
    if kind == "retained":
        n, d = fraction(expected["value"])
        if answer["scaled_value"]*d != n*answer["value_denominator"]:
            raise AssertionError("native value differs from the frozen retained reference")
    else:
        if (answer["scaled_value"] != int(expected["scaled_value"])
                or answer["value_denominator"] != int(expected["value_denominator"])):
            raise AssertionError("wide native arithmetic differs from the fixed closed form")
    children = expected["children"]
    children = None if children is None else [int(x) for x in children]
    if (answer["action"] != expected["action"] or answer["rank"] != int(expected["rank"])
            or answer["children"] != children or parsed["counters"] != expected["counters"]):
        raise AssertionError("native policy, original rank, children, or counters differ")


def verify_call(directory, sequence, protocol_sha):
    intent_path = directory/"INTENT.json"
    done_path = directory/"DONE.json"
    receipt_path = directory/"RECEIPT.json"
    intent, done, receipt = read(intent_path), read(done_path), read(receipt_path)
    key = "integer-bellman-native01/"+str(sequence)
    for obj in (intent, done):
        if (type(obj.get("sequence")) is not int or obj["sequence"] != sequence
                or obj.get("request_key") != key or obj.get("protocol_sha256") != protocol_sha):
            raise ValueError("call identity differs")
    if (done["intent"] != adapter.identity(intent_path.read_bytes())
            or done["receipt"] != adapter.identity(receipt_path.read_bytes())
            or intent["image"] != adapter.IMAGE):
        raise ValueError("call completion binding differs")
    inputs = [(directory/(name+".bin")).read_bytes() for name in ("config", "query", "before")]
    for name, data in zip(("config", "query", "before"), inputs):
        if intent[name] != adapter.identity(data):
            raise ValueError("call input differs")
    returned = [(directory/("returned_"+str(i)+".bin")).read_bytes() for i in range(3)]
    code, after = adapter.validate_receipt(receipt, returned, *inputs)
    if type(done["status"]) is not int or done["status"] != code or done["after"] != adapter.identity(after):
        raise ValueError("call completion data differs")
    return code, after


def run(prepared, hepta, output, expected_protocol):
    prepared = Path(prepared).resolve(strict=True)
    protocol_raw = (prepared/"PROTOCOL.json").read_bytes()
    protocol_sha = adapter.identity(protocol_raw)["sha256"]
    if protocol_sha != expected_protocol:
        raise ValueError("externally frozen protocol digest differs")
    protocol = read(prepared/"PROTOCOL.json")
    verify_files(prepared, read(prepared/"FROZEN.json"))
    expected_runtime = adapter.identity(adapter.canonical(protocol["runtime_binding"]))["sha256"]
    if protocol["runtime_identity"] != expected_runtime:
        raise ValueError("runtime binding differs")
    source_root = Path(__file__).parent.parent.parent.parent
    for relative, expected in protocol["runtime_binding"]["source_manifest"].items():
        if adapter.identity((source_root/relative).read_bytes()) != expected:
            raise ValueError("currently loaded frozen source differs: "+relative)
    if platform.python_version() != PYTHON or platform.machine() != HOST_MACHINE:
        raise ValueError("declared native host Python or architecture differs")
    output = Path(output).resolve()
    if output != (Path.home()/".cache/ib56618/r").resolve():
        raise ValueError("frozen short task-owned execution directory required")
    output.mkdir(parents=True, exist_ok=False)
    adapter.syncdir(output.parent)
    temporary = output/"tmp"
    temporary.mkdir(exist_ok=False)
    os.environ["TMPDIR"] = str(temporary)
    import tempfile
    tempfile.tempdir = str(temporary)
    adapter.save(output/"RUN_INTENT.json", dict(protocol_sha256=protocol_sha,
        runtime_identity=expected_runtime, max_attempts=1, planned_native_calls=526,
        started_unix_ns=time.time_ns(), temp_policy="task-owned output/tmp; no shared environment edit"))
    started = time.monotonic_ns()
    plan = prepared/"plan"
    calls = 0
    totals = dict(retained=0, width=0, rejection=0)
    node_counts = dict(nodes=0, massKernelCalls=0, upperBoundStops=0, zeroMassReturns=0, zeroDiscountShortcuts=0)
    admission = None
    native = None
    try:
        cases = []
        for row in read(prepared/"ADMISSION.json"):
            values = [(plan/row[name]).read_bytes() for name in ("config", "query", "before")]
            for name, data in zip(("config", "query", "before"), values):
                if adapter.identity(data) != row[name+"_identity"]:
                    raise ValueError("frozen admission input differs")
            cases.append(dict(function=adapter.FUNCTION, arguments=[dict(bytes_hex=x.hex()) for x in values],
                expected=dict(status="returned", values=[row["expected_status"]])))
        native = adapter.NativeIntegerBellman(hepta, output/"native",
            (plan/"source/integer_mass_bellman.hepta").read_bytes(), cases, protocol_sha)
        admission = adapter.admission_summary(output/"native")
        entries = [("retained", x) for x in read(plan/"SCHEDULE.json")]
        entries += [("width", x) for x in read(plan/"WIDTH_FIXTURES.json")]
        entries += [("rejection", x) for x in read(plan/"REJECTIONS.json")]
        if len(entries) != 520:
            raise ValueError("owned finite budget differs")
        for kind, entry in entries:
            sequence = calls+1
            if kind == "rejection":
                config, query, before = [(plan/entry["buffers"][name]["path"]).read_bytes()
                    for name in ("config", "query", "output")]
                expected_status = entry["expected_status"]
                name = entry["name"]
            else:
                config, query, before = ((plan/entry["config"]).read_bytes(),
                    (plan/entry["query"]).read_bytes(), (plan/"OUTPUT_TEMPLATE.bmo").read_bytes())
                expected_status = 0
                name = str(entry["index"]) if kind == "retained" else entry["name"]
            code, after, receipt = native.invoke(config, query, before,
                "integer-bellman-native01/"+str(sequence))
            calls += 1
            directory = output/"native/calls"/format(sequence, "04d")
            restored_code, restored_after = verify_call(directory, sequence, protocol_sha)
            if (code != expected_status or restored_code != code or restored_after != after):
                raise AssertionError("actual native status or retained bytes differ")
            parsed = None
            if code == 0:
                parsed = raw.parse_output(after)
                if (parsed["first"] != bool(raw.read32(query, 4)) or parsed["depth"] != raw.read32(query, 8)
                        or parsed["prune"] != bool(raw.read32(query, 12))
                        or raw.read32(after, L.OUT_P) != raw.read32(config, 32)
                        or raw.read32(after, L.OUT_H) != raw.read32(config, 36)):
                    raise AssertionError("returned query or model parameter binding differs")
                expected = entry["expected_retained"] if kind == "retained" else entry["expected"]
                compared(parsed, expected, kind)
                if kind == "retained":
                    independent = entry["independent_full_alpha_retained"]
                    n, d = fraction(independent["value"])
                    if (parsed["answer"]["scaled_value"]*d != n*parsed["answer"]["value_denominator"]
                            or parsed["answer"]["rank"] != int(independent["rank"])):
                        raise AssertionError("frozen independent full-alpha result differs")
                for key, value in parsed["counters"].items():
                    node_counts[key] += value
            elif after != before:
                raise AssertionError("rejected output was changed")
            totals[kind] += 1
            adapter.save(directory/"COMPARISON.json", dict(kind=kind, name=name, sequence=sequence,
                status="passed", protocol_sha256=protocol_sha, actual_status=code,
                after=adapter.identity(after), parsed=parsed,
                interpretation="retained fixed numerical qualification, not an independent natural sample"))
            if sequence % 40 == 0 or sequence == 520:
                adapter.save(output/"checkpoints"/(format(sequence, "04d")+".json"),
                    dict(completed_owned_calls=sequence, admission_native_calls=6, completed_categories=totals,
                        protocol_sha256=protocol_sha, last_completion=adapter.identity((directory/"DONE.json").read_bytes()),
                        last_comparison=adapter.identity((directory/"COMPARISON.json").read_bytes())))
                print(json.dumps(dict(completed_owned_calls=sequence, admission_native_calls=6)), flush=True)
        native.close()
        native = None
        adapter.pin(Path(hepta).resolve(strict=True))
        if totals != dict(retained=480, width=8, rejection=32) or calls != 520:
            raise AssertionError("finite budget accounting differs")
        adapter.save(output/"RESULT.json", dict(status="passed", protocol_sha256=protocol_sha,
            runtime_identity=expected_runtime, source_sha256=adapter.SOURCE_SHA, image=adapter.IMAGE,
            installation=adapter.INSTALLATION, categories=totals, owned_native_calls=520,
            admission_native_calls=admission["measured_calls"], actual_total_native_calls=526,
            returned_node_counters=node_counts, elapsed_ns=time.monotonic_ns()-started,
            new_reference_query_calls=0, new_natural_samples=0, new_GPU_calls=0,
            scope=protocol["scope"], admission=admission,
            timing_scope="single finite qualification including process, service, artifact, and durable I/O costs; not a performance comparison"))
    except BaseException as error:
        if native is not None:
            try:
                native.close()
            except BaseException as cleanup:
                error.add_note("qualification cleanup also failed: "+repr(cleanup))
        try:
            root = output/"native/calls"
            intents = sorted(root.glob("*/INTENT.json"))
            receipts = sorted(root.glob("*/RECEIPT.json"))
            completed = sorted(root.glob("*/DONE.json"))
            adapter.save(output/"FAILURE.json", dict(type=type(error).__name__, error=str(error),
                protocol_sha256=protocol_sha, successfully_compared_categories=totals,
                observed_returned_calls=calls, admission=admission,
                presence_only=dict(intents=len(intents), receipts=len(receipts), completions=len(completed),
                    unresolved=[str(x.parent.relative_to(output)) for x in intents
                        if not (x.parent/"DONE.json").exists()]),
                accounting="presence counts are not a numerical qualification; incomplete build/native outcomes remain unknown and are not replayed",
                elapsed_ns=time.monotonic_ns()-started))
        except BaseException as secondary:
            error.add_note("qualification failure save also failed: "+repr(secondary))
        raise
    print(json.dumps(dict(status="passed", actual_total_native_calls=526)), flush=True)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("--plan", type=Path, required=True)
    prep.add_argument("--output", type=Path, required=True)
    execute = sub.add_parser("run")
    execute.add_argument("--prepared", type=Path, required=True)
    execute.add_argument("--hepta", type=Path, required=True)
    execute.add_argument("--output", type=Path, required=True)
    execute.add_argument("--expected-protocol", required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.plan, args.output)
    else:
        run(args.prepared, args.hepta, args.output, args.expected_protocol)


if __name__ == "__main__":
    main()

