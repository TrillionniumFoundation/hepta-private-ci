"""Fixed video V2 execution and private artifact retention."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
import zlib

PACKET_B64 = None
ARMS = ("hcsn_2993", "mlp_2993", "hcsn_2995", "mlp_2995")
CAP = 4 * 1024 * 1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def archive_bytes(members):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, raw in sorted(members.items()):
            archive.writestr(name, raw)
    return buffer.getvalue()


def main():
    os.umask(0o077)
    started = time.monotonic()
    available = sorted(os.sched_getaffinity(0))
    if len(available) < 2:
        raise RuntimeError("frozen video V2 requires two available CPU affinity entries")
    os.sched_setaffinity(0, set(available[:2]))
    resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
    packet = json.loads(zlib.decompress(base64.b64decode(PACKET_B64, validate=True)))
    assert packet["schema"] == "hepta.video-v2-transport-inputs.v1"
    assert len(packet["sources"]) == 18
    destination = Path.cwd()
    work = Path(tempfile.mkdtemp(prefix="hepta-video-v2-"))
    public, private_inputs, private_examples = {}, {}, {}
    private_arms = {name: {} for name in ARMS}
    source_identities = {}
    for name, row in packet["sources"].items():
        relative = Path(name)
        assert not relative.is_absolute() and ".." not in relative.parts
        raw = base64.b64decode(row["base64"], validate=True)
        assert len(raw) == row["bytes"] and sha(raw) == row["sha256"]
        target = work / "source" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        public["source/" + name] = raw
        source_identities[name] = {key: value for key, value in row.items() if key != "base64"}
    assert source_identities["PREPIXEL_SOURCE_FREEZE_V2.json"]["sha256"] == "43153f1f7fa3eda6c5dfeb88c379ea67dc2834f8902cb688aa9d29be67b59305"
    private_root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    assert private_root.is_absolute() and private_root.is_dir()
    assert set(packet["private_inputs"]) == {"DATA_MANIFEST.json", "train.npz", "validation.npz", "test.npz"}
    for name, row in packet["private_inputs"].items():
        path = private_root / name
        assert path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1
        raw = path.read_bytes()
        assert len(raw) == row["bytes"] <= CAP and sha(raw) == row["sha256"]
        private_inputs["inputs/" + name] = raw
    assert sum(map(len, private_inputs.values())) == 2121193
    manifest_sha = packet["private_inputs"]["DATA_MANIFEST.json"]["sha256"]
    assert manifest_sha == "c2e6505fd848d7282475fd367aa534843ff576d5e7d197dcf3defb1f332bc16d"
    output = work / "private_results"
    command = [sys.executable, "-B", str(work / "source/train_video_v2.py"),
               "--private-inputs", str(private_root), "--input-manifest-sha256", manifest_sha,
               "--output", str(output)]
    env = dict(os.environ, OMP_NUM_THREADS="2", MKL_NUM_THREADS="2",
               OPENBLAS_NUM_THREADS="2", NUMEXPR_NUM_THREADS="2",
               PYTHONDONTWRITEBYTECODE="1")
    out_path, err_path = work / "train.stdout.log", work / "train.stderr.log"
    science_started = time.monotonic()
    timed_out = False
    with out_path.open("xb") as out, err_path.open("xb") as err:
        process = subprocess.Popen(command, cwd=work / "source", env=env,
                                   stdout=out, stderr=err, start_new_session=True)
        try:
            code = process.wait(timeout=480)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=3)
            code = 124
    scientific_seconds = time.monotonic() - science_started
    public["logs/train.stdout.log"] = out_path.read_bytes()
    public["logs/train.stderr.log"] = err_path.read_bytes()
    allowed_public = {"QUALIFICATION.json", "SEALED_SELECTION.json"}
    for arm in ARMS:
        for name in ("INITIAL_QUALIFICATION.json", "SELECTED_QUALIFICATION.json",
                     "TRAINING_RESULT.json", "TRAIN_PROGRESS.jsonl"):
            allowed_public.add(arm + "/" + name)
        for step in (0, 50, 100, 200, 400):
            allowed_public.add(arm + "/validation_" + str(step).zfill(4) + ".json")
    if output.exists():
        for path in sorted(output.rglob("*")):
            assert not path.is_symlink()
            if not path.is_file():
                continue
            relative = path.relative_to(output)
            name = relative.as_posix()
            raw = path.read_bytes()
            if name in allowed_public:
                public["results/" + name] = raw
            elif relative.parts[0] in private_arms:
                private_arms[relative.parts[0]]["results/" + name] = raw
            else:
                private_examples["results/" + name] = raw
    report, report_error = {}, None
    primary = output / "QUALIFICATION.json"
    if primary.is_file():
        try:
            report = json.loads(primary.read_bytes())
        except (ValueError, UnicodeError) as error:
            report_error = type(error).__name__ + ": " + str(error)
    sources_unchanged = all(sha((work / "source" / name).read_bytes()) == row["sha256"]
                            for name, row in source_identities.items())
    inputs_unchanged = all(sha((private_root / name).read_bytes()) == row["sha256"]
                           for name, row in packet["private_inputs"].items())
    passed = code == 0 and report.get("passed") is True and sources_unchanged and inputs_unchanged
    receipt = dict(schema="hepta.video-v2-transport.v1", execution_passed=passed,
        scientific_exit_code=code, timed_out=timed_out, scientific_elapsed_seconds=scientific_seconds,
        elapsed_seconds=time.monotonic()-started, command=command, working_directory=str(work),
        bundle_sha256=sha(Path(__file__).read_bytes()), python=platform.python_version(),
        source_identities=source_identities, private_input_identities=packet["private_inputs"],
        sources_unchanged=sources_unchanged, inputs_unchanged=inputs_unchanged,
        primary_report_parse_error=report_error, scientific_report_passed=report.get("passed"),
        execution_complete=report.get("execution_complete"),
        all_training_steps_completed=report.get("all_training_steps_completed"),
        resources=dict(affinity=sorted(os.sched_getaffinity(0)), torch_threads=2,
            torch_interop_threads=1, scientific_timeout_seconds=480,
            rlimit_as_soft_hard=list(resource.getrlimit(resource.RLIMIT_AS)),
            child_peak_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
            process_tree_limit_evidence="separate provider or ROG supervisor receipt"),
        scope="Fixed two-seed two-arm causal video experiment; test accessed after all validation choices sealed.",
        global_ndu_improvement_claimed=False, private_weights_and_predictions_published=False)
    public["RUN_RECEIPT.json"] = (json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    groups = {"video_v2_public_results.zip": public,
              "video_v2_private_inputs.zip": private_inputs,
              "video_v2_private_examples.zip": private_examples}
    for arm, members in private_arms.items():
        groups["video_v2_private_" + arm + ".zip"] = members
    artifacts = {}
    for name, members in groups.items():
        raw = archive_bytes(members)
        if len(raw) > CAP:
            # Preserve an oversize archive outside the provider collector directory.
            retained = work / name
            retained.write_bytes(raw)
            raise RuntimeError("artifact over profile cap; retained at " + str(retained))
        path = destination / name
        with path.open("xb") as handle:
            handle.write(raw)
        assert sha(path.read_bytes()) == sha(raw)
        artifacts[name] = dict(bytes=len(raw), sha256=sha(raw),
            is_private=name != "video_v2_public_results.zip", members=len(members),
            uncompressed_bytes=sum(map(len, members.values())))
    assert sum(row["bytes"] for row in artifacts.values()) <= 96*1024*1024
    receipt["artifacts"] = artifacts
    with (destination / "bundle_receipt.json").open("x") as handle:
        json.dump(receipt, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({key: value for key, value in receipt.items()
        if key not in ("source_identities", "private_input_identities")}), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
