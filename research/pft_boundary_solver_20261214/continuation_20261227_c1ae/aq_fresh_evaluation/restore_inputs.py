#!/usr/bin/env python3
"""Restore frozen bytes only; never import or execute scientific code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import stat
import time
import urllib.parse
import urllib.request

PIN = json.loads(r'''{
  "source": {
    "PROTOCOL.json": {
      "bytes": 10672,
      "sha256": "ce019afef9e29cdff468394a04ad4eac379c2e829e23fdee49c0857f98857b50"
    },
    "boundary_core.py": {
      "bytes": 5702,
      "sha256": "9c23334a965917d262177e8c088c3c63e63fb5b8940ec2045b282ebd8f68d41d"
    },
    "build_candidate.py": {
      "bytes": 20190,
      "sha256": "805441e358eaba31469e0ea00f2498389399b014ef31d9e3e63f74a96c052fa7"
    },
    "data_model.py": {
      "bytes": 5843,
      "sha256": "523a3b71faf623c9170f729d2321ba9a9321f04e9441d32653b3dd1708b02c91"
    },
    "evaluate_fresh.py": {
      "bytes": 13177,
      "sha256": "3a22d9e9879283c98223f732c183a96a91bd495a1b9282599d40c8be50fd5d14"
    },
    "execution_support.py": {
      "bytes": 11740,
      "sha256": "e4b9c2e61cc0e733a2f800f68da4530edf16b3277c963f87048c689792a89969"
    },
    "independent_checks.py": {
      "bytes": 5173,
      "sha256": "700e6c419dd07e0775666b146ab84cb552ddde364a3d35bd48b8d239615d54ef"
    },
    "launch_stage.py": {
      "bytes": 6184,
      "sha256": "0311e73e29f2b4e890e935c5b95da060f433b71add7fcec22de05cb2c8f37237"
    },
    "metric_core.py": {
      "bytes": 6897,
      "sha256": "cc7cdc39e6d68023603a85d75bd9307c4f42e7b148cea723d8998bcc38021137"
    },
    "prior_run_boundary.py": {
      "bytes": 18577,
      "sha256": "ac0708b8e142d5f1cf1d1a3c77a950873f423b10865612ff0201d1dfa294111d"
    },
    "run_stage.py": {
      "bytes": 5220,
      "sha256": "6b636abfd7435b9db6f34ba87ec78bdda947bc72438db2a8bb3fc9392aea5537"
    }
  },
  "models": {
    "config.json": {
      "bytes": 698,
      "sha256": "f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17"
    },
    "generation_config.json": {
      "bytes": 111,
      "sha256": "494cbba887cc299273f0c54d7612596918e74c7881a27cbd95e4e7e2464ea090"
    },
    "model.safetensors": {
      "bytes": 28143920,
      "sha256": "116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1"
    },
    "special_tokens_map.json": {
      "bytes": 441,
      "sha256": "10b8c8852c1e1f70b54d9aff61728408c28971c0e97a6c5a7b2debbd1d3e9c0c"
    },
    "tokenizer.json": {
      "bytes": 2114042,
      "sha256": "870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2"
    },
    "tokenizer_config.json": {
      "bytes": 4834,
      "sha256": "eee017c5bd133137f45907bd0a6e781e2ccd1a533734b7ed2a2f2f4446659809"
    }
  },
  "construction": {
    "AQ_HEAD.npz": {
      "bytes": 15214913,
      "sha256": "609d8fde9e91c3d55bf7ed72a888110932b3484e5e98d95387d06b5273518da4"
    },
    "CANDIDATE_IDENTITY.json": {
      "bytes": 504,
      "sha256": "4179aa69d7a36a6fa3e507edad40297e504f0b82be5b1853dc69bf9361f78bc3"
    },
    "COMPLETION.json": {
      "bytes": 1809,
      "sha256": "26dc82fdf98b56bade6f5d150a69aa5ef418d2945707200bf519f34296c05b27"
    },
    "CONSTRUCTION_INPUTS.npz": {
      "bytes": 63773,
      "sha256": "4387f910ab127e3c7d3faae4a47be8b74dd95349678b24a01da668bf8e0eb9c0"
    },
    "FACTORS.npz": {
      "bytes": 404380,
      "sha256": "2e935068173cd00681c7387c89d098007d92570a31dd7dc76d90fafcd4bfff7a"
    },
    "FINAL_MANIFEST.json": {
      "bytes": 1925,
      "sha256": "b4f962179674fb178195388bd9eddfe879e509a52afc924a08af3aded62a4ac2"
    },
    "LAUNCH_RECEIPT.json": {
      "bytes": 1194,
      "sha256": "865fb96bf5d8f55452ca32078f09136a484a5ad08f2a13a1b1f36ec7980c122f"
    },
    "RESULTS.json": {
      "bytes": 48957,
      "sha256": "8e3340a2d9473a0903a574933d26b6eb90c40b0059d6d2543f4699eb3d02dea4"
    },
    "SOURCE_MANIFEST.json": {
      "bytes": 2704,
      "sha256": "59e80572762b0dcfd87ce42fa7781969d00f59f35d21da0bc78d11b15a93b356"
    }
  },
  "binding": {
    "bytes": 1739,
    "sha256": "60086b2d5f614ce055811b907d598c7fc7f06b34bb82a171456f820ab0079d7b"
  },
  "paths": {
    "direct": "/home/qian-qi/HeptaRuntimeTasks/pft-direct-sequence-0bf8-20261222-v1/artifacts/direct_boundary_v1",
    "model_cache": "/home/qian-qi/HeptaRuntimeTasks/pft-direct-sequence-0bf8-20261222-v1/artifacts/direct_boundary_v1/model_cache"
  },
  "model_url": "https://huggingface.co/EleutherAI/pythia-14m/resolve/cf967c0a9a04383db6f7b1108d86b2962634b4ac",
  "source_commit": "381592a13f9d834dbf6aadf393692fa9af7f5a7d",
  "result_commit": "9c6a95edc220021af828db888ba555263b9cc29f",
  "aq_array_sha256": "fd27d33a6feec7db2c65948455df51f893d98d1770b20ed93166ce186bf0707b",
  "aq_manifest": {
    "bytes": 848,
    "sha256": "bfa0058f8461d8caea8aa29c0a2cbe60dff59cca85a2128ea907070cb97f0050"
  },
  "ae_manifest": {
    "bytes": 1084,
    "sha256": "0688d28f164b0321843ef4f9a433e5742dc1376074c87e278f3323964971c654"
  },
  "ae_head": {
    "bytes": 15214928,
    "sha256": "80872c57935bb45079efea5fb934ae6ae76fc67422aa5f8cfe4069771f1ca921"
  }
}''')

REPO = "TrillionniumFoundation/hepta-private-ci"
BASE = ("research/pft_boundary_solver_20261214/continuation_20261222/"
        "shared_field_generalization_0bf8_v1/")
SOURCE = BASE + "covariance_head_fixed_endpoint_v1/"
AE_ARCHIVE = BASE + "direct_sequence_boundary_v1/run_v1/"
BINDING_PATH = ("research/pft_boundary_solver_20261214/continuation_20261227_c1ae/"
                "aq_fresh_evaluation/BINDING.json")
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/pft-c1ae0dcd7982-aq-eval-v1")
SCIENTIFIC_OUT = TASK / "evaluation"
CHUNK = 1024 * 1024
SCHEMA = "pft.fixed_endpoint_covariance_head.evaluation_binding.v1"


def no_symlinks(path):
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("absolute normalized path required")
    for item in reversed([path] + list(path.parents)):
        try:
            mode = item.lstat().st_mode
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(mode):
            raise ValueError("symlink refused: " + str(item))
    return path


def directory(path):
    path = no_symlinks(path)
    for item in reversed([path] + list(path.parents)):
        try:
            item.mkdir(mode=0o700)
        except FileExistsError:
            pass
        if not stat.S_ISDIR(item.lstat().st_mode) or item.is_symlink():
            raise ValueError("non-directory or symlink parent: " + str(item))


def open_regular(path):
    path = no_symlinks(path)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("nonregular input: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise ValueError("nonregular input: " + str(path))
    return os.fdopen(fd, "rb")


def identity(path):
    digest, size = hashlib.sha256(), 0
    with open_regular(path) as stream:
        for block in iter(lambda: stream.read(CHUNK), b""):
            digest.update(block)
            size += len(block)
    return {"bytes": size, "sha256": digest.hexdigest()}


def checked(path, expected):
    with open_regular(path) as stream:
        if os.fstat(stream.fileno()).st_size != expected["bytes"]:
            raise ValueError("byte length differs; will not overwrite: " + str(path))
    actual = identity(path)
    if actual != expected:
        raise ValueError("bytes differ; will not overwrite: " + str(path))
    return actual


def json_file(path):
    with open_regular(path) as stream:
        content = stream.read(1024 * 1024 + 1)
    if len(content) > 1024 * 1024:
        raise ValueError("JSON metadata exceeds fixed bound")
    return json.loads(content)


def raw_url(commit, path):
    return "https://raw.githubusercontent.com/" + REPO + "/" + commit + "/" + path


class HTTPSRedirects(urllib.request.HTTPRedirectHandler):
    def __init__(self):
        super().__init__()
        self.observed = []

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urllib.parse.urlsplit(newurl)
        if target.scheme != "https":
            raise ValueError("non-HTTPS redirect refused")
        self.observed.append({"status": code, "host": target.hostname})
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Restore:
    def __init__(self, binding_commit, deadline_seconds):
        self.started, self.cpu = time.monotonic(), time.process_time()
        self.deadline = self.started + deadline_seconds
        no_symlinks(TASK)
        if not TASK.is_dir():
            raise ValueError("root-created task directory is required")
        self.assert_science_absent()
        self.receipts = TASK / "restore_receipts" / (str(time.time_ns()) + "-" + str(os.getpid()))
        directory(self.receipts)
        self.journal = self.receipts / "EVENTS.jsonl"
        with self.journal.open("x", encoding="utf-8"):
            pass
        self.record = {
            "schema": "pft.aq-fresh.byte-restoration.v1",
            "binding_commit": binding_commit, "binding_sha256": PIN["binding"]["sha256"],
            "source_commit": PIN["source_commit"], "construction_result_commit": PIN["result_commit"],
            "restore_script": identity(Path(__file__).absolute()), "pid": os.getpid(),
            "task_root": str(TASK), "scientific_out": str(SCIENTIFIC_OUT),
            "deadline_seconds": deadline_seconds, "started_unix_ns": time.time_ns(),
            "files": [], "transfers": [], "downloaded_artifact_body_bytes": 0,
            "local_assembly_bytes_written": 0, "reused_verified_bytes": 0,
            "http_tls_wire_bytes": None,
            "transfer_scope": "Final artifact-response body bytes only; HTTP/TLS headers, redirect bodies, TCP/IP overhead and lower-layer retransmissions unmeasured.",
            "network_automatic_retries": 0, "scientific_evaluate_started": False,
            "construct_started": False, "model_imports_or_forwards": 0,
            "validation_file_accesses_by_script": 0, "ready_for_separate_evaluation": False,
        }

    def assert_science_absent(self):
        for path in (SCIENTIFIC_OUT, SCIENTIFIC_OUT.with_name(SCIENTIFIC_OUT.name + "-launch")):
            no_symlinks(path)
            if os.path.lexists(path):
                raise FileExistsError("scientific output must remain absent: " + str(path))

    def budget(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("restoration deadline exceeded")

    def emit(self, event):
        event = dict(event, elapsed_seconds=time.monotonic() - self.started)
        with self.journal.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def retained(self, path, spec, action):
        self.record["files"].append(dict(path=str(path), action=action, **spec))
        self.emit(dict(event="file_verified", path=str(path), action=action, **spec))

    def reuse(self, path, spec):
        no_symlinks(path)
        if os.path.lexists(path):
            checked(path, spec)
            self.record["reused_verified_bytes"] += spec["bytes"]
            self.retained(path, spec, "existing_exact_bytes")
            return True
        return False

    def partial(self, target):
        directory(target.parent)
        partial = target.with_name(target.name + ".partial")
        no_symlinks(partial)
        fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        return partial, os.fdopen(fd, "wb")

    def publish(self, partial, target, spec):
        checked(partial, spec)
        no_symlinks(target)
        os.link(partial, target, follow_symlinks=False)
        partial.unlink()
        fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


    def download(self, url, target, spec):
        self.budget()
        if self.reuse(target, spec):
            return target
        transfer = {"url": url, "target": str(target), "expected": spec,
                    "status": "started", "observed_body_bytes": 0}
        self.record["transfers"].append(transfer)
        self.emit(dict(event="download_started", **transfer))
        began = time.monotonic()
        redirects = HTTPSRedirects()
        try:
            partial, stream = self.partial(target)
            transfer["partial"] = str(partial)
            with stream:
                request = urllib.request.Request(
                    url, headers={"User-Agent": "hepta-aq-byte-restore/1", "Accept-Encoding": "identity"})
                opener = urllib.request.build_opener(redirects)
                with opener.open(request, timeout=min(30, self.deadline - time.monotonic())) as response:
                    transfer["response_host"] = urllib.parse.urlsplit(response.geturl()).hostname
                    size = response.headers.get("Content-Length")
                    if size is not None and int(size) != spec["bytes"]:
                        raise ValueError("HTTP Content-Length differs from pinned byte length")
                    if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                        raise ValueError("encoded response refused")
                    while True:
                        self.budget()
                        block = response.read(min(CHUNK, spec["bytes"] - transfer["observed_body_bytes"] + 1))
                        if not block:
                            break
                        transfer["observed_body_bytes"] += len(block)
                        self.record["downloaded_artifact_body_bytes"] += len(block)
                        stream.write(block)
                        if transfer["observed_body_bytes"] > spec["bytes"]:
                            raise ValueError("download exceeds pinned byte length")
                    stream.flush()
                    os.fsync(stream.fileno())
            self.publish(partial, target, spec)
            transfer["status"] = "verified_and_published"
            self.retained(target, spec, "downloaded_exact_bytes")
            return target
        except BaseException as error:
            transfer["status"] = "failed_partial_retained"
            transfer["error"] = {"type": type(error).__name__, "message": str(error)}
            raise
        finally:
            transfer["redirects"] = redirects.observed
            transfer["wall_seconds"] = time.monotonic() - began
            self.emit(dict(event="download_finished", **transfer))

    def assemble(self, sources, target, spec):
        self.budget()
        if self.reuse(target, spec):
            return target
        partial, stream = self.partial(target)
        self.emit({"event": "assembly_started", "partial": str(partial), "target": str(target)})
        try:
            with stream:
                for source, source_spec in sources:
                    checked(source, source_spec)
                    with open_regular(source) as part:
                        for block in iter(lambda: part.read(CHUNK), b""):
                            self.budget()
                            stream.write(block)
                            self.record["local_assembly_bytes_written"] += len(block)
                stream.flush()
                os.fsync(stream.fileno())
            self.publish(partial, target, spec)
            self.retained(target, spec, "concatenated_exact_original_bytes")
            return target
        except BaseException as error:
            self.emit({"event": "assembly_failed_partial_retained", "partial": str(partial),
                       "error_type": type(error).__name__, "message": str(error)})
            raise

    def archive(self, label, repository_dir, manifest_name, manifest_spec, expected_paths, output, output_spec):
        archive = TASK / "restore_archive" / label
        manifest = self.download(raw_url(PIN["result_commit"], repository_dir + manifest_name),
                                 archive / manifest_name, manifest_spec)
        value = json_file(manifest)
        if value.get("schema") != "raw-byte-parts-v1":
            raise ValueError("raw-parts schema differs")
        if value.get("output") != dict(name=output.name, **output_spec):
            raise ValueError("raw-parts output identity differs")
        parts = value.get("parts", [])
        if len(parts) != 2 or [item.get("path") for item in parts] != expected_paths:
            raise ValueError("fixed two-part paths differ")
        offset = 0
        for item in parts:
            if item.get("offset") != offset or type(item.get("bytes")) is not int or not 0 < item["bytes"] <= 8388608:
                raise ValueError("part offsets or sizes differ")
            if re.fullmatch("[0-9a-f]{64}", item.get("sha256", "")) is None:
                raise ValueError("invalid part SHA")
            offset += item["bytes"]
        if offset != output_spec["bytes"]:
            raise ValueError("parts do not cover complete original output")
        if self.reuse(output, output_spec):
            return output
        sources = []
        for item in parts:
            spec = {key: item[key] for key in ("bytes", "sha256")}
            part = self.download(raw_url(PIN["result_commit"], repository_dir + item["path"]),
                                 archive / item["path"], spec)
            sources.append((part, spec))
        return self.assemble(sources, output, output_spec)


    def run(self):
        # Always read the published binding first, even if a local copy exists.
        remote_binding = self.download(
            raw_url(self.record["binding_commit"], BINDING_PATH),
            self.receipts / "PUBLISHED_BINDING.json", PIN["binding"])
        binding = json_file(remote_binding)
        if (binding.get("schema") != SCHEMA
                or binding.get("source_commit") != PIN["source_commit"]
                or binding.get("protocol_sha256") != PIN["source"]["PROTOCOL.json"]["sha256"]
                or binding.get("construction_result_commit") != PIN["result_commit"]
                or binding.get("publisher_verified_commit_contains_actual_AQ_and_results") is not True
                or binding.get("AQ_array_sha256") != PIN["aq_array_sha256"]
                or binding.get("construction_files") != PIN["construction"]):
            raise ValueError("published binding differs from fixed archive contract")
        self.emit({"event": "published_binding_verified_before_input_restoration"})
        self.assemble([(remote_binding, PIN["binding"])], TASK / "BINDING.json", PIN["binding"])

        source = TASK / "source"
        for name, spec in PIN["source"].items():
            self.download(raw_url(PIN["source_commit"], SOURCE + name), source / name, spec)
        protocol = json_file(source / "PROTOCOL.json")
        if (protocol["paths"]["model_cache"] != PIN["paths"]["model_cache"]
                or protocol["paths"]["direct"] != PIN["paths"]["direct"]
                or protocol["model"]["base_url"] != PIN["model_url"]
                or protocol["model"]["files"] != {name: spec["sha256"] for name, spec in PIN["models"].items()}
                or protocol["source_sha256"] != {name: spec["sha256"] for name, spec in PIN["source"].items() if name != "PROTOCOL.json"}):
            raise ValueError("fixed source/model path contract differs")

        construction = TASK / "construction"
        for name, spec in PIN["construction"].items():
            if name != "AQ_HEAD.npz":
                self.download(raw_url(PIN["result_commit"], SOURCE + "construct_run_v1/" + name),
                              construction / name, spec)
        self.archive("AQ", SOURCE + "AQ_HEAD_delivery/", "MANIFEST.json", PIN["aq_manifest"],
                     ["parts/part-000.bin", "parts/part-001.bin"],
                     construction / "AQ_HEAD.npz", PIN["construction"]["AQ_HEAD.npz"])
        self.archive("AE", AE_ARCHIVE, "EDITED_HEAD.parts.json", PIN["ae_manifest"],
                     ["EDITED_HEAD.npz.part-000", "EDITED_HEAD.npz.part-001"],
                     Path(PIN["paths"]["direct"]) / "EDITED_HEAD.npz", PIN["ae_head"])
        for name, spec in PIN["models"].items():
            self.download(PIN["model_url"] + "/" + name, Path(PIN["paths"]["model_cache"]) / name, spec)

        required = [(source / name, spec) for name, spec in PIN["source"].items()]
        required += [(construction / name, spec) for name, spec in PIN["construction"].items()]
        required += [(Path(PIN["paths"]["model_cache"]) / name, spec) for name, spec in PIN["models"].items()]
        required += [(TASK / "BINDING.json", PIN["binding"]),
                     (Path(PIN["paths"]["direct"]) / "EDITED_HEAD.npz", PIN["ae_head"])]
        for path, spec in required:
            self.budget()
            checked(path, spec)
        self.assert_science_absent()
        self.record["required_files_verified"] = len(required)
        self.record["ready_for_separate_evaluation"] = True
        self.emit({"event": "all_28_required_files_verified_scientific_output_absent"})

    def finish(self, error):
        self.record.update(preparation_wall_seconds=time.monotonic() - self.started,
                           preparation_cpu_seconds=time.process_time() - self.cpu,
                           ended_unix_ns=time.time_ns(), success=error is None)
        if error is not None:
            self.record["ready_for_separate_evaluation"] = False
            self.record["error"] = {"type": type(error).__name__, "message": str(error)}
        receipt = self.receipts / "RESTORE_RECEIPT.json"
        with receipt.open("x", encoding="utf-8") as stream:
            json.dump(self.record, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({"success": error is None, "receipt": str(receipt),
                          "receipt_sha256": identity(receipt)["sha256"],
                          "downloaded_artifact_body_bytes": self.record["downloaded_artifact_body_bytes"],
                          "preparation_wall_seconds": self.record["preparation_wall_seconds"],
                          "scientific_evaluate_started": False}, sort_keys=True), flush=True)


def alarm_expired(_signum, _frame):
    raise TimeoutError("whole restoration deadline exceeded; partials retained")


def terminated(_signum, _frame):
    raise InterruptedError("restoration terminated; partials retained")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binding-commit", required=True)
    parser.add_argument("--deadline-seconds", type=int, default=300)
    args = parser.parse_args()
    if re.fullmatch("[0-9a-f]{40}", args.binding_commit) is None:
        parser.error("--binding-commit must be a full lowercase Git commit")
    if not 30 <= args.deadline_seconds <= 900:
        parser.error("--deadline-seconds must be between 30 and 900")
    restore = Restore(args.binding_commit, args.deadline_seconds)
    error = None
    signal.signal(signal.SIGALRM, alarm_expired)
    signal.signal(signal.SIGTERM, terminated)
    signal.setitimer(signal.ITIMER_REAL, args.deadline_seconds)
    try:
        restore.run()
    except BaseException as caught:
        error = caught
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        restore.finish(error)
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
