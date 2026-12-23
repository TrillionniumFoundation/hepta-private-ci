"""Exercise the built Rust adapter using actual pinned HF code and private assets.

The test-only causal BPE vocabulary has an independent merge oracle. A missing
built Rust executable is a failure. This does not qualify a production model.
"""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

SPEC = importlib.util.spec_from_file_location(
    "generation_rust_fixture",
    Path(__file__).with_name("test_generation_tokenizer_artifact.py"),
)
FIXTURE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FIXTURE)
OWNER = FIXTURE.OWNER


def one_case(args, directory, mutation):
    artifact = directory / "artifacts"
    artifact.mkdir()
    manifest, _, vocabulary = FIXTURE.fixture(artifact)
    scripts = directory / "scripts"
    scripts.mkdir()
    for name in (
        "generation_tokenizer_artifact.py",
        "exact_tokenizer_artifact.py",
        "exact_tokenizer_pins.json",
    ):
        shutil.copyfile(Path(__file__).with_name(name), scripts / name)
    runtime = args.runtime_root
    if mutation == "runtime":
        runtime = directory / "runtime"
        shutil.copytree(args.runtime_root, runtime)
    payloads = [
        "ab",
        "a",
        "b",
        "é你好",
        'a\0b\n\\"',
        "ab" * 602,
        OWNER.canonical({"model": "synthetic-causal-bpe", "input": "ab 你好"}).decode(),
    ]
    cases = [
        {"payload": text, "expected_tokens": len(FIXTURE.oracle_ids(text, vocabulary))}
        for text in payloads
    ]
    python = Path(sys.executable).resolve()
    config = {
        "python": str(python),
        "python_sha256": OWNER.digest(python.read_bytes()),
        "producer": str(scripts / "generation_tokenizer_artifact.py"),
        "runtime_root": str(runtime),
        "artifact_root": str(artifact),
        "manifest": str(manifest),
        "manifest_sha256": OWNER.digest(manifest.read_bytes()),
        "profile_sha256": OWNER.digest(OWNER.canonical(OWNER.PROFILE)),
        "attempt_id": "actual-private-qualification-attempt",
        "mode": "mutation" if mutation else "positive",
        "cases": cases,
    }
    path = directory / "rust-input.json"
    path.write_bytes(OWNER.canonical(config))
    command = [str(args.rust_probe), str(path)]
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
        env={"TOKENIZERS_PARALLELISM": "false", "HF_HUB_OFFLINE": "1"},
    )
    for pipe in (process.stdin, process.stdout, process.stderr):
        os.set_blocking(pipe.fileno(), False)
    deadline = time.monotonic() + 40
    output, errors, changed = bytearray(), bytearray(), False
    try:
        while True:
            if time.monotonic() >= deadline:
                raise TimeoutError("Rust adapter qualification parent deadline")
            progress = False
            for pipe, buffer in ((process.stdout, output), (process.stderr, errors)):
                try:
                    block = os.read(pipe.fileno(), 4096)
                except BlockingIOError:
                    continue
                if len(buffer) + len(block) > 16 * 1024:
                    raise ValueError(
                        "Rust adapter qualification output exceeded its bound"
                    )
                buffer.extend(block)
                progress |= bool(block)
            if errors:
                raise ValueError(errors.decode("utf-8", errors="replace"))
            if mutation and not changed and b"\n" in output:
                first, remainder = output.split(b"\n", 1)
                assert json.loads(first) == {
                    "phase": "prepared",
                    "qualified_production_model": False,
                }
                output = bytearray(remainder)
                target = {
                    "asset": artifact / "tokenizer.json",
                    "manifest": manifest,
                    "producer": scripts / "generation_tokenizer_artifact.py",
                    "runtime": runtime / "tokenizers" / "__init__.py",
                }[mutation]
                target.write_bytes(target.read_bytes() + b" ")
                assert os.write(process.stdin.fileno(), b"1") == 1
                changed = True
            ended = os.waitid(
                os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT
            )
            if ended is not None:
                # All output is tiny, but still drain after observing exit.
                for pipe, buffer in (
                    (process.stdout, output),
                    (process.stderr, errors),
                ):
                    while True:
                        try:
                            block = os.read(pipe.fileno(), 4096)
                        except BlockingIOError:
                            break
                        if not block:
                            break
                        if len(buffer) + len(block) > 16 * 1024:
                            raise ValueError(
                                "Rust adapter terminal output exceeded its bound"
                            )
                        buffer.extend(block)
                break
            if not progress:
                time.sleep(0.001)
    finally:
        # The original group leader is still unreaped when signalling. The
        # adapter itself must have checked cleanup of its separately owned helper.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        status = process.wait(timeout=2)
        for pipe in (process.stdin, process.stdout, process.stderr):
            pipe.close()
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            absent = True
        else:
            absent = False
        assert absent
    assert status == 0 and not errors, (status, bytes(errors))
    result = json.loads(output)
    assert result["passed_functional"] is True and result["checked_close"] is True
    assert result["production_model_binding_qualified"] is False
    assert result["actual_memory_consumer_qualified"] is False
    if mutation:
        assert changed and result["mutation_rejected"] is True
    else:
        assert len(result["cases"]) == len(cases)
        for actual, expected in zip(result["cases"], cases, strict=True):
            assert actual == {
                "payload_sha256": OWNER.digest(expected["payload"].encode()),
                "payload_bytes": len(expected["payload"].encode()),
                "context_tokens": expected["expected_tokens"],
                "provider_tokens": expected["expected_tokens"],
            }
    return {
        "mutation": mutation,
        "actual_argv": command,
        "result": result,
        "rust_leader_reaped": True,
        "rust_group_absent": absent,
        "returncode": status,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-root", type=Path, required=True)
    parser.add_argument("--rust-probe", type=Path, required=True)
    args = parser.parse_args()
    if not all(
        path.is_absolute() and path.exists()
        for path in (args.runtime_root, args.rust_probe)
    ):
        raise ValueError(
            "actual absolute pinned runtime and built Rust executable required"
        )
    observations = []
    with tempfile.TemporaryDirectory(
        prefix="hepta-generation-rust-interoperation-"
    ) as temporary:
        for mutation in (None, "asset", "manifest", "producer", "runtime"):
            directory = Path(temporary).resolve() / (mutation or "positive")
            directory.mkdir()
            observations.append(one_case(args, directory, mutation))
    print(
        json.dumps(
            {
                "schema": "hepta.generation-tokenizer-rust-real-engine-qualification.v1",
                "passed_functional": True,
                "case_count": len(observations),
                "observations": observations,
                "rust_probe_sha256": OWNER.digest(args.rust_probe.read_bytes()),
                "host": {"uname": list(os.uname()), "python": sys.version},
                "skip_count": 0,
                "production_model_binding_qualified": False,
                "actual_memory_consumer_qualified": False,
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
