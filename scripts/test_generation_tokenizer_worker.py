"""Actual fixed-worker protocol and pin checks with the pinned HF engine.

The causal BPE assets are qualification-only. Neither their selection nor these
timings authorize a hosted model. The unchanged one-second burst is measured
after actual worker preparation, on the recorded executing host.
"""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

FIXTURE_PATH = Path(__file__).with_name("test_generation_tokenizer_artifact.py")
SPEC = importlib.util.spec_from_file_location(
    "real_generation_worker_fixture", FIXTURE_PATH
)
FIXTURE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FIXTURE)
OWNER = FIXTURE.OWNER


class FixedWorker:
    def __init__(self, root, runtime):
        path, manifest, self.vocabulary = FIXTURE.fixture(root)
        argv = [
            sys.executable,
            "-I",
            "-S",
            "-B",
            str(FIXTURE.PRODUCER),
            "serve",
            "--artifact-root",
            str(root),
            "--runtime-root",
            str(runtime),
            "--manifest",
            str(path),
            "--manifest-sha256",
            OWNER.digest(path.read_bytes()),
            "--provider-id",
            manifest["provider_id"],
            "--model",
            manifest["model"],
            "--revision",
            manifest["revision"],
            "--profile-sha256",
            OWNER.digest(OWNER.canonical(OWNER.PROFILE)),
        ]
        self.started = time.perf_counter_ns()
        self.deadline = time.monotonic() + 30
        self.closed = False
        self.process = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
            env={"TOKENIZERS_PARALLELISM": "false", "HF_HUB_OFFLINE": "1"},
        )
        for pipe in (self.process.stdin, self.process.stdout, self.process.stderr):
            os.set_blocking(pipe.fileno(), False)
        try:
            self.observation = self.exchange(b"", self.deadline)
        except BaseException:
            self.close()
            raise
        self.startup_ns = time.perf_counter_ns() - self.started

    def exchange(self, request, deadline, *, fragment=False):
        written, output, errors = 0, bytearray(), bytearray()
        while True:
            if time.monotonic() >= min(self.deadline, deadline):
                raise TimeoutError("fixed worker parent deadline")
            progress = False
            for pipe, buffer in (
                (self.process.stdout, output),
                (self.process.stderr, errors),
            ):
                try:
                    block = os.read(pipe.fileno(), 4096)
                except BlockingIOError:
                    continue
                if not block:
                    raise RuntimeError("fixed worker closed its stream")
                if len(buffer) + len(block) > 16 * 1024:
                    raise RuntimeError("fixed worker stream exceeded its bound")
                buffer.extend(block)
                progress = True
            if errors:
                raise RuntimeError(
                    "fixed worker rejected input: "
                    + errors.decode("utf-8", errors="replace")
                )
            if written < len(request):
                try:
                    count = os.write(
                        self.process.stdin.fileno(),
                        request[written : written + (1 if fragment else 4096)],
                    )
                except BlockingIOError:
                    count = 0
                written += count
                progress |= count > 0
            exited = os.waitid(
                os.P_PID, self.process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT
            )
            if exited is not None:
                raise RuntimeError("fixed worker exited before a complete observation")
            if len(output) >= 4:
                size = int.from_bytes(output[:4], "big")
                if not 0 < size <= 16 * 1024 - 4 or len(output) > size + 4:
                    raise RuntimeError("invalid fixed worker response frame")
                if len(output) == size + 4:
                    assert written == len(request)
                    return json.loads(output[4:])
            if not progress:
                time.sleep(min(0.001, max(0, deadline - time.monotonic())))

    def count(self, payload, *, fragment=False):
        begin = time.perf_counter_ns()
        value = self.exchange(
            len(payload).to_bytes(4, "big") + payload,
            time.monotonic() + 1,
            fragment=fragment,
        )
        expected_ids = FIXTURE.oracle_ids(payload.decode("utf-8"), self.vocabulary)
        assert value == {
            "schema": "hepta.generation-tokenizer-count.v1",
            "binding": self.observation,
            "payload_bytes": len(payload),
            "payload_sha256": OWNER.digest(payload),
            "token_count": len(expected_ids),
            "token_ids_sha256": OWNER.digest(
                b"".join(i.to_bytes(4, "big") for i in expected_ids)
            ),
        }
        elapsed = time.perf_counter_ns() - begin
        assert elapsed < 1_000_000_000
        return {
            "payload_bytes": len(payload),
            "payload_sha256": OWNER.digest(payload),
            "token_count": len(expected_ids),
            "elapsed_ns": elapsed,
        }

    def ready(self):
        original_deadline = self.deadline
        observed = self.exchange(
            OWNER.OBSERVE_FRAME.to_bytes(4, "big"), time.monotonic() + 1
        )
        assert observed == self.observation and self.deadline == original_deadline
        return {
            "same_original_owner": True,
            "deadline_renewed": False,
            "all_runtime_and_asset_pins_rechecked": True,
        }

    def close(self):
        if self.closed:
            return self.cleanup
        self.closed = True
        # The leader is never polled/reaped before signalling its own group.
        try:
            os.killpg(self.process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        status = self.process.wait(timeout=2)
        for pipe in (self.process.stdin, self.process.stdout, self.process.stderr):
            if not pipe.closed:
                pipe.close()
        try:
            os.killpg(self.process.pid, 0)
        except ProcessLookupError:
            absent = True
        else:
            absent = False
        assert absent
        self.cleanup = {
            "pid": self.process.pid,
            "leader_reaped": True,
            "returncode": status,
            "group_absent": absent,
        }
        return self.cleanup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-root", type=Path, required=True)
    args = parser.parse_args()
    cases, rejections, cleanup = [], [], []
    with tempfile.TemporaryDirectory(
        prefix="hepta-fixed-generation-worker-"
    ) as directory:
        root = Path(directory).resolve()
        positive = root / "positive"
        positive.mkdir()
        worker = FixedWorker(positive, args.runtime_root)
        try:
            readiness = worker.ready()
            for payload in (
                b"ab",
                b"a",
                b"b",
                "é你好".encode(),
                b'a\0b\n\\"',
                b"ab" * 602,
            ):
                cases.append(worker.count(payload, fragment=True))
            memory = [f"memory {i}: ab 你好".encode() for i in range(16)]
            canonical = OWNER.canonical(
                {"context": [value.decode() for value in memory]}
            )
            request = OWNER.canonical(
                {"model": worker.observation["model"], "input": canonical.decode()}
            )
            started = time.perf_counter_ns()
            burst = [worker.count(payload) for payload in [*memory, canonical, request]]
            burst_ns = time.perf_counter_ns() - started
            assert burst_ns < 1_000_000_000
            observation = worker.observation
            startup_ns = worker.startup_ns
            assert worker.ready() == readiness
        finally:
            cleanup.append(worker.close())
        for name, request in (
            ("empty-frame", b"\0\0\0\0"),
            ("oversize-frame", (OWNER.MAX_PAYLOAD_BYTES + 1).to_bytes(4, "big")),
            ("invalid-utf8", b"\0\0\0\1\xff"),
            ("asset-changed-after-preparation", b"\0\0\0\2ab"),
            ("asset-changed-before-readiness", OWNER.OBSERVE_FRAME.to_bytes(4, "big")),
        ):
            selected = root / name
            selected.mkdir()
            worker = FixedWorker(selected, args.runtime_root)
            try:
                if name.startswith("asset-changed-"):
                    path = selected / "tokenizer.json"
                    path.write_bytes(path.read_bytes() + b" ")
                try:
                    worker.exchange(request, time.monotonic() + 1)
                except RuntimeError as error:
                    rejections.append({"case": name, "observed": str(error)})
                else:
                    raise AssertionError("worker admitted " + name)
            finally:
                cleanup.append(worker.close())
    assert len(rejections) == 5 and len(cleanup) == 6
    print(
        json.dumps(
            {
                "schema": "hepta.generation-tokenizer-fixed-worker-real-engine.v1",
                "passed": True,
                "original_memory_one_second_limit_changed": False,
                "original_worker_total_wall_seconds": 30,
                "original_worker_total_cpu_seconds": 15,
                "original_worker_address_bytes": 1024**3,
                "stream_limit_bytes": 16 * 1024,
                "startup_outside_burst_ns": startup_ns,
                "same_worker_fragmented_cases": cases,
                "same_worker_complete_18_count_burst": burst,
                "complete_burst_elapsed_ns": burst_ns,
                "negative_cases": rejections,
                "cleanup": cleanup,
                "binding": observation,
                "pre_memory_readiness": readiness,
                "host": {
                    "uname": list(os.uname()),
                    "python": sys.version,
                    "executable": sys.executable,
                },
                "skip_count": 0,
                "production_model_binding_qualified": False,
                "actual_memory_consumer_qualified": False,
                "rust_adapter_executed": False,
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
