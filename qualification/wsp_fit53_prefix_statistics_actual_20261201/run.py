"""One exact supplement over retained words; no model or DP reexecution."""
import time

STARTED = time.monotonic()

from fractions import Fraction
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import struct
import sys
import traceback

SIZES = (("IID", 4096), ("OOD", 2496))
ARMS = ("KEEP", "EDIT", "GD128_FULL", "GD128_EIGHTH")
CONTRASTS = ("EDIT-KEEP", "EDIT-GD128_EIGHTH")
FAMILY = tuple((d, c) for d, _ in SIZES for c in CONTRASTS)
PREFIX = dict(first_batch=0, last_batch=102, IID=4096, OOD=2496)
SOURCE_NAMES = {
    "run.py", "owned_process.py", "STATISTICAL_PROTOCOL.json", "THEORY.md",
    "prefix_statistics.py", "test_prefix_statistics.py",
    "vendor/fixed_statistics.py", "vendor/reference/exact_confirmation.py",
}
OWNER_LIMITS = dict(child_wall_seconds=24, cleanup_wall_seconds=3,
                    whole_cpu_seconds=20, whole_wall_seconds=30)
BODY_LIMITS = dict(cpu_seconds=15, wall_seconds=20, os_cpu_soft_hard=[18, 20],
                   scientific_output_bytes=4 << 20)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def checked(path, expected, maximum):
    if (type(expected) is not dict or set(expected) != {"bytes", "sha256"}
            or type(expected["bytes"]) is not int or not 0 <= expected["bytes"] <= maximum
            or type(expected["sha256"]) is not str or len(expected["sha256"]) != 64):
        raise ValueError("complete bounded original byte pin required")
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != expected["bytes"]:
        raise ValueError("original regular file and complete length")
    with path.open("rb") as stream:
        raw = stream.read(expected["bytes"] + 1)
    if pin(raw) != expected:
        raise ValueError("complete original bytes or SHA changed")
    return raw


def put(directory, name, raw):
    if Path(name).name != name or len(raw) > 1 << 20:
        raise ValueError("bounded owned artifact")
    with (directory / name).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return pin(raw)


def rational(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def main():
    if len(sys.argv) != 5 or not sys.dont_write_bytecode:
        raise ValueError("python -B run.py PROTOCOL SHA INPUTS OUTPUT")
    protocol_path, protocol_sha, inputs_path, output = sys.argv[1:]
    out = Path(output)
    out.mkdir(parents=True, exist_ok=False)
    work = {}
    state = dict(schema="hepta-fit53-prefix-statistics-progress-v1", stage="STARTED",
                 source_files_verified=[], inputs_verified={}, work=work,
                 primary_contrasts_unpacked=[], utility_summaries_completed=[])
    last_prefix = [0.0]

    def flush():
        raw = canonical(state)
        if len(raw) > 128 << 10:
            raise ValueError("bounded failure/progress prefix")
        temporary = out / "PREFIX.tmp"
        with temporary.open("wb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, out / "PREFIX.json")
        last_prefix[0] = time.monotonic()

    def budget():
        now = time.monotonic()
        if time.process_time() > 15 or now - STARTED > 20:
            raise TimeoutError("supplement whole body15CPU/20wall including setup")
        if now - last_prefix[0] >= 0.5:
            flush()

    error = None
    result = dict(schema="hepta-fit53-prefix-statistics-owned-body-v1", status="FAILED",
                  protocol_sha256=protocol_sha, input_manifest=None,
                  statistical_result=None, utility_descriptions=None)
    try:
        # The unmodified owner starts with120/125; this reviewed child narrows it.
        hard = resource.getrlimit(resource.RLIMIT_CPU)[1]
        if hard != resource.RLIM_INFINITY and hard < 20:
            raise ValueError("inherited CPU ceiling below the declared entry contract")
        resource.setrlimit(resource.RLIMIT_CPU, (18, 20))
        if (resource.getrlimit(resource.RLIMIT_AS)[0] != 2 << 30
                or len(os.sched_getaffinity(0)) != 1):
            raise ValueError("original single-child owner resource contract")
        flush(); budget()
        source = Path(protocol_path).resolve().parent
        if Path(protocol_path).is_symlink() or Path(protocol_path).stat().st_size > 64 << 10:
            raise ValueError("bounded protocol file")
        raw_protocol = Path(protocol_path).read_bytes()
        if hashlib.sha256(raw_protocol).hexdigest() != protocol_sha:
            raise ValueError("complete execution protocol identity")
        p = json.loads(raw_protocol)
        if (p["schema"] != "hepta-fit53-prefix-statistics-actual-v1"
                or p["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY"
                or p["limits"] != OWNER_LIMITS or p["body_limits"] != BODY_LIMITS
                or p["prefix"] != PREFIX or set(p["source_files"]) != SOURCE_NAMES
                or set(p["input_pins"]) != {"collector_seal", "contrast_words", "utility_words"}):
            raise ValueError("fixed single supplement/source/input/resource contract")
        state["stage"] = "SOURCE_AUTHENTICATION"
        for name in sorted(SOURCE_NAMES):
            checked(source / name, p["source_files"][name], 64 << 10)
            state["source_files_verified"].append(name)
            budget()
        statistical_raw = checked(source / "STATISTICAL_PROTOCOL.json",
                                  p["statistical_protocol"], 64 << 10)
        statistical = json.loads(statistical_raw)
        if (statistical["schema"] != "hepta-preunblinding-prefix-supplement-statistical-freeze-v1"
                or statistical["status"] != "STATISTICAL_SPEC_FROZEN_READER_PENDING_NO_OUTCOMES"
                or statistical["contrasts"] != [d + "/" + c for d, c in FAMILY]
                or any(p["source_files"][name] != expected
                       for name, expected in statistical["source_files"].items())):
            raise ValueError("unchanged pre-unblinding statistical source closure")
        if any(name in sys.modules for name in
               ("prefix_statistics", "fixed_statistics", "reference", "reference.exact_confirmation", "numpy")):
            raise ValueError("unexpected statistical/numeric module preload")
        spec = importlib.util.spec_from_file_location("prefix_statistics", source / "prefix_statistics.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        for loaded, name in ((module, "prefix_statistics.py"),
                             (module.F, "vendor/fixed_statistics.py"),
                             (module.F.E, "vendor/reference/exact_confirmation.py")):
            if Path(loaded.__file__).resolve() != (source / name).resolve():
                raise ValueError("authenticated source import origin")
        if tuple(module.FAMILY) != FAMILY or module.SIZES != dict(SIZES):
            raise ValueError("fixed four primary domain-indexed contrasts")
        budget()

        state["stage"] = "SEALED_INPUT_AUTHENTICATION"
        raw_inputs = checked(inputs_path, p["input_manifest_pin"], 64 << 10)
        config = json.loads(raw_inputs)
        if (type(config) is not dict or set(config) !=
                {"schema", "collector_seal", "contrast_words", "utility_words"}
                or config["schema"] != "hepta-fit53-prefix-statistics-inputs-v1"
                or any(type(config[k]) is not str for k in p["input_pins"])):
            raise ValueError("exact private input manifest")
        result["input_manifest"] = put(out, "INPUTS.original.json", raw_inputs)
        inputs = {}
        for name, maximum in (("collector_seal", 1 << 20),
                              ("contrast_words", 105472), ("utility_words", 210944)):
            inputs[name] = checked(config[name], p["input_pins"][name], maximum)
            state["inputs_verified"][name] = pin(inputs[name])
            work["authenticated_input_bytes"] = work.get("authenticated_input_bytes", 0) + len(inputs[name])
            budget()
        if len(inputs["contrast_words"]) != 105472 or len(inputs["utility_words"]) != 210944:
            raise ValueError("all13184 contrast and26368 utility binary64 words")
        seal = json.loads(inputs["collector_seal"])
        if (seal["schema"] != "hepta-fit53-prefix-collector-seal-v1" or seal["status"] != "COMPLETE"
                or seal["statistical_protocol_sha256"] != p["statistical_protocol"]["sha256"]
                or seal["prefix"] != PREFIX or type(seal["original_batches_authenticated"]) is not int
                or seal["original_batches_authenticated"] != 103
                or seal["contrast_words"] != p["input_pins"]["contrast_words"]
                or seal["utility_words"] != p["input_pins"]["utility_words"]):
            raise ValueError("complete source-bound collector seal; no interior omission")
        put(out, "COLLECTOR_SEAL.original.json", inputs["collector_seal"])
        put(out, "CONTRASTS.original.f64", inputs["contrast_words"])
        put(out, "UTILITIES.original.f64", inputs["utility_words"])
        flush(); budget()

        state["stage"] = "EXACT_UTILITY_DESCRIPTIONS"
        descriptions = {}
        offset = 0
        for domain, n in SIZES:
            descriptions[domain] = {}
            for arm in ARMS:
                raw = inputs["utility_words"][offset:offset + 8 * n]
                offset += 8 * n
                total = Fraction()
                for (value,) in struct.iter_unpack("<d", raw):
                    work["utility_words_attempted"] = work.get("utility_words_attempted", 0) + 1
                    budget()
                    if not math.isfinite(value) or not -3 <= value <= 2:
                        raise ValueError("original finite utility gate[-3,2]")
                    work["utility_fraction_additions_attempted"] = work.get("utility_fraction_additions_attempted", 0) + 1
                    total += Fraction.from_float(value)
                    work["utility_fraction_additions_completed"] = work.get("utility_fraction_additions_completed", 0) + 1
                work["utility_mean_divisions_attempted"] = work.get("utility_mean_divisions_attempted", 0) + 1
                mean = total / n
                work["utility_mean_divisions_completed"] = work.get("utility_mean_divisions_completed", 0) + 1
                descriptions[domain][arm] = dict(n=n, original_words=pin(raw),
                    mean_exact=rational(mean), mean_display=float(mean), descriptive_only=True)
                state["utility_summaries_completed"].append(domain + "/" + arm)
                budget()
        if offset != len(inputs["utility_words"]):
            raise ValueError("complete fixed utility layout")
        result["utility_descriptions"] = put(out, "UTILITY_DESCRIPTIONS.json", canonical(dict(
            schema="hepta-fit53-frozen-four-arm-utility-descriptions-v1", results=descriptions,
            new_tests=0, selection=False, difference_words_recomputed=False)))

        state["stage"] = "ORIGINAL_CONTRAST_WORDS"
        family = {}
        offset = 0
        for domain, contrast in FAMILY:
            n = dict(SIZES)[domain]
            raw = inputs["contrast_words"][offset:offset + 8 * n]
            offset += 8 * n
            family[domain, contrast] = [v[0] for v in struct.iter_unpack("<d", raw)]
            work["contrast_words_unpacked"] = work.get("contrast_words_unpacked", 0) + n
            state["primary_contrasts_unpacked"].append(dict(domain=domain, contrast=contrast, n=n, words=pin(raw)))
            budget()
        if offset != len(inputs["contrast_words"]):
            raise ValueError("complete fixed contrast layout")
        state["stage"] = "STATISTICAL_CORE_SINGLE_CALL"
        work["statistical_family_calls_attempted"] = 1
        flush(); budget()
        evidence = module.evaluate(family, work, budget)
        work["statistical_family_calls_completed"] = 1
        budget()
        result["statistical_result"] = put(out, "STATISTICS.json", canonical(evidence))
        result["statistical_gate_status"] = evidence["status"]
        result["input_pins"] = dict(p["input_pins"])
        result["status"] = "COMPLETE"
        budget()
    except BaseException as exc:
        error = exc
        result["status"] = "FAILED"
        result["error"] = dict(type=type(exc).__name__, message=str(exc)[:4096],
                               traceback=traceback.format_exc()[-16384:])
    state["stage"] = result["status"]
    state["error"] = result.get("error")
    state["work"] = dict(work)
    flush()
    result.update(work=dict(work), prefix=pin((out / "PREFIX.json").read_bytes()),
        original8192_family_complete=False, original8192_confirmatory_result="INCOMPLETE_UNKNOWN_SUFFIX",
        new_entropy=0, new_worlds=0, new_model_calls=0, new_head_calls=0, new_DP_calls=0,
        new_solver_calls=0, new_candidate_or_alpha_selection=0, new_CI_inversions=0,
        original_difference_words_recomputed=False, production_adoption=False,
        python_version=sys.version, affinity=sorted(os.sched_getaffinity(0)),
        self_cpu_before_final_write=time.process_time(), wall_before_final_write=time.monotonic() - STARTED,
        cost_scope="Child cumulative CPU includes setup and all exact arithmetic; owner/external wait4 is inclusive, not additive.",
        unmeasured_tail="final result serialization/write, directory fsync and interpreter exit; external owner exit is additionally required")
    raw_result = canonical(result)
    if sum(x.stat().st_size for x in out.iterdir() if x.is_file()) + len(raw_result) > 4 << 20:
        raise ValueError("fixed4MiB complete scientific output cap")
    put(out, "RESULT.json", raw_result)
    descriptor = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    if error is not None:
        raise error


if __name__ == "__main__":
    main()
