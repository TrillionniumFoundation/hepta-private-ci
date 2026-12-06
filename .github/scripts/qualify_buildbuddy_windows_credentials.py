#!/usr/bin/env python3
"""Qualify the opt-in Windows carrier with real Bazel and synthetic TLS RPCs.

The fixture peer deliberately rejects Execution after authentication. This is
transport qualification, not an operator-workload build or a production RPC.
"""

import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import time

import grpc


BAZEL_SHA256 = "463faee497df2913854d80776784137cb47f42960b4ef4e4f85068c8da4849a8"
EXECUTION = "/build.bazel.remote.execution.v2.Execution/Execute"


def varint(value):
    output = bytearray()
    while value > 127:
        output.append((value & 127) | 128)
        value >>= 7
    output.append(value)
    return bytes(output)


def integer(field, value):
    return varint(field << 3) + varint(value)


def message(field, value):
    return varint((field << 3) | 2) + varint(len(value)) + value


class Peer(grpc.GenericRpcHandler):
    def __init__(self):
        self.key = None
        self.calls = []

    def observe(self, method, context):
        headers = {}
        for name, value in context.invocation_metadata():
            headers.setdefault(name, []).append(value)
        registry = [
            name
            for name in headers
            if name.startswith("x-buildbuddy-platform.container-registry-")
        ]
        correct = headers.get("x-buildbuddy-api-key") == [self.key] and not registry
        self.calls.append(
            {
                "method": method,
                "expected_headers_match": correct,
                "registry_header_count": len(registry),
                "tls": bool(context.auth_context()),
            }
        )
        if not correct:
            context.abort(grpc.StatusCode.UNAUTHENTICATED, "synthetic header mismatch")

    def service(self, details):
        method = details.method

        def unary(request, context):
            self.observe(method, context)
            if method.endswith("/GetCapabilities"):
                cache = integer(1, 1) + message(2, integer(1, 1))
                execution = integer(1, 1) + integer(2, 1)
                version = integer(1, 2)
                return (
                    message(1, cache)
                    + message(2, execution)
                    + message(4, version)
                    + message(5, version)
                )
            if method.endswith("/FindMissingBlobs"):
                return b""
            context.abort(grpc.StatusCode.UNIMPLEMENTED, "unsupported synthetic RPC")

        def execute(request, context):
            self.observe(method, context)
            context.abort(
                grpc.StatusCode.FAILED_PRECONDITION,
                "credential transport fixture intentionally does not execute actions",
            )
            yield b""

        return (
            grpc.unary_stream_rpc_method_handler(execute)
            if method == EXECUTION
            else grpc.unary_unary_rpc_method_handler(unary)
        )


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)


def main():
    if os.name != "nt":
        raise SystemExit("This qualification requires native Windows.")
    root, bazel = (Path(value).resolve() for value in sys.argv[1:])
    root.mkdir()
    assert sha(bazel) == BAZEL_SHA256
    scripts = Path(__file__).resolve().parent
    sources = {
        name: sha(scripts / name)
        for name in (
            "run_bazel_with_buildbuddy.py",
            "buildbuddy_api_credentials.py",
            "buildbuddy_registry_credential_helper.py",
            "buildbuddy_private_registry.py",
            "buildbuddy_windows_credentials.py",
            "buildbuddy_windows_credentials.cmd",
            "buildbuddy_windows_security.py",
        )
    }
    workspace = root / "workspace"
    workspace.mkdir()
    (workspace / "MODULE.bazel").write_text(
        'module(name = "windows_credential_transport")\n'
    )
    (workspace / "BUILD.bazel").write_text(
        'load(":probe.bzl", "probe")\nfilegroup(name = "empty")\nprobe(name = "probe")\n'
    )
    (workspace / "probe.bzl").write_text(
        "def _impl(ctx):\n"
        "    output = ctx.actions.declare_file('probe.txt')\n"
        "    ctx.actions.run(outputs = [output], executable = 'cmd.exe', arguments = ['/d', '/c', 'echo fixture > ' + output.path], mnemonic = 'CredentialPipeProbe')\n"
        "    return [DefaultInfo(files = depset([output]))]\n"
        "probe = rule(implementation = _impl)\n"
    )
    (workspace / ".bazelrc").write_text(
        "common:buildbuddy-generic --remote_cache=grpcs://remote.buildbuddy.io\ncommon:buildbuddy-openai --remote_cache=grpcs://openai.buildbuddy.io\n"
    )
    public = {
        "PATH",
        "SYSTEMROOT",
        "SYSTEMDRIVE",
        "TEMP",
        "TMP",
        "COMSPEC",
        "PATHEXT",
        "USERPROFILE",
        "LOCALAPPDATA",
        "APPDATA",
        "OS",
        "PROCESSOR_ARCHITECTURE",
    }
    environment = {name: os.environ[name] for name in public if name in os.environ}
    startup = [
        "--nohome_rc",
        "--nosystem_rc",
        "--host_jvm_args=-Xmx512m",
        "--output_user_root=" + str(root / "bazel-output"),
    ]
    # Resolve the tiny fixture's ordinary Bazel platform inputs before giving
    # only this JVM a private hosts file. No system hosts/DNS setting is changed.
    warmup = subprocess.run(
        [
            str(bazel),
            "--batch",
            *startup,
            "build",
            "--incompatible_autoload_externally=",
            "//:empty",
        ],
        cwd=workspace,
        env=environment,
        capture_output=True,
        timeout=180,
    )
    (root / "warmup.stdout").write_bytes(warmup.stdout)
    (root / "warmup.stderr").write_bytes(warmup.stderr)
    assert warmup.returncode == 0, "keyless fixture platform preparation failed"
    tls = root / "fixture-tls"
    tls.mkdir()
    certificate_script = root / "certificate.ps1"
    certificate_script.write_text(
        "param([string]$Destination)\n"
        "$ErrorActionPreference='Stop'\n"
        "$rsa=[System.Security.Cryptography.RSA]::Create(2048)\n"
        "$req=[System.Security.Cryptography.X509Certificates.CertificateRequest]::new('CN=remote.buildbuddy.io',$rsa,[System.Security.Cryptography.HashAlgorithmName]::SHA256,[System.Security.Cryptography.RSASignaturePadding]::Pkcs1)\n"
        "$san=[System.Security.Cryptography.X509Certificates.SubjectAlternativeNameBuilder]::new()\n"
        "$san.AddDnsName('remote.buildbuddy.io'); $san.AddDnsName('openai.buildbuddy.io')\n"
        "$req.CertificateExtensions.Add($san.Build())\n"
        "$cert=$req.CreateSelfSigned([DateTimeOffset]::UtcNow.AddMinutes(-1),[DateTimeOffset]::UtcNow.AddDays(1))\n"
        "[IO.File]::WriteAllText((Join-Path $Destination 'ca.pem'),$cert.ExportCertificatePem())\n"
        "[IO.File]::WriteAllText((Join-Path $Destination 'key.pem'),$rsa.ExportPkcs8PrivateKeyPem())\n"
        "$cert.Dispose(); $rsa.Dispose()\n"
    )
    subprocess.run(
        ["pwsh", "-NoProfile", "-File", str(certificate_script), str(tls)],
        check=True,
        capture_output=True,
        timeout=20,
    )
    hosts = root / "hosts"
    hosts.write_text("127.0.0.1 remote.buildbuddy.io openai.buildbuddy.io localhost\n")
    environment.update(
        CODEX_BAZEL_BIN=str(bazel),
        RUNNER_OS="Windows",
        GITHUB_ACTIONS="true",
        GITHUB_EVENT_NAME="push",
        PYTHONDONTWRITEBYTECODE="1",
    )
    peer = Peer()
    server = grpc.server(concurrent.futures.ThreadPoolExecutor(max_workers=4))
    server.add_generic_rpc_handlers((peer,))
    credentials = grpc.ssl_server_credentials(
        (((tls / "key.pem").read_bytes(), (tls / "ca.pem").read_bytes()),)
    )
    assert server.add_secure_port("127.0.0.1:443", credentials) == 443
    server.start()
    records, paths, canaries, previous_logs = [], [], [], set()
    expected_methods = [
        "/build.bazel.remote.execution.v2.Capabilities/GetCapabilities",
        "/build.bazel.remote.execution.v2.ContentAddressableStorage/FindMissingBlobs",
        EXECUTION,
        "/build.bazel.remote.execution.v2.ContentAddressableStorage/FindMissingBlobs",
    ]
    try:
        for case in ("api-first", "api-rotated", "trusted-tenant", "api-after-tenant"):
            evidence = root / case
            evidence.mkdir()
            values = {
                "BUILDBUDDY_API_KEY": "fixture-win-api-" + secrets.token_hex(24),
                "HEPTA_RBE_REGISTRY_USERNAME": "fixture-win-reader-"
                + secrets.token_hex(8),
                "HEPTA_RBE_REGISTRY_PASSWORD": "fixture-win-password-"
                + secrets.token_hex(24),
            }
            canaries.extend(values.values())
            current = {
                **environment,
                **values,
                "GITHUB_REPOSITORY": "openai/codex"
                if case == "trusted-tenant"
                else "TrillionniumFoundation/hepta-private-ci",
            }
            host = (
                "openai.buildbuddy.io"
                if case == "trusted-tenant"
                else "remote.buildbuddy.io"
            )
            peer.key = values["BUILDBUDDY_API_KEY"]
            first = len(peer.calls)
            command = [
                sys.executable,
                "-B",
                str(scripts / "run_bazel_with_buildbuddy.py"),
                *startup,
                "--host_jvm_args=-Djdk.net.hosts.file=" + str(hosts),
                "build",
                "--announce_rc",
                "--incompatible_autoload_externally=",
                "--jobs=1",
                "--spawn_strategy=remote",
                "--remote_executor=grpcs://" + host,
                "--tls_certificate=" + str(tls / "ca.pem"),
                "--remote_retries=0",
                "--remote_timeout=15s",
                "--remote_accept_cached=false",
                "--build_event_json_file=" + str(evidence / "events.json"),
                "--execution_log_json_file=" + str(evidence / "execution.json"),
                "--",
                "//:probe",
            ]
            assert not any(
                value in argument for value in canaries for argument in command
            )
            started = time.monotonic()
            process = subprocess.Popen(
                command,
                cwd=workspace,
                env=current,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            timed_out = False
            try:
                stdout, stderr = process.communicate(timeout=180)
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()  # The carrier's kill-on-close Job Object owns its tree.
                stdout, stderr = process.communicate(timeout=20)
            (evidence / "stdout.log").write_bytes(stdout)
            (evidence / "stderr.log").write_bytes(stderr)
            logs = set()
            for path in (root / "bazel-output").rglob("*"):
                if (
                    path.is_file()
                    and not path.is_symlink()
                    and (
                        path.name in {"command.log", "jvm.out", "java.log"}
                        or path.name.startswith("java.log.")
                    )
                ):
                    target = (
                        evidence
                        / "bazel-logs"
                        / path.relative_to(root / "bazel-output")
                    )
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(path, target)
                    if re.search(r"\.\d+$", path.name):
                        logs.add(path.name)
            # Warmup is also a batch JVM. Identify this invocation's log by
            # its credential-file marker, not by assuming a particular count.
            own_logs = [
                path
                for path in (evidence / "bazel-logs").rglob("java.log.*")
                if "HEPTA_RBE_CREDENTIAL_FILE" in path.read_text(errors="replace")
                and path.name not in previous_logs
            ]
            previous_logs = logs
            events_path = evidence / "events.json"
            events = (
                [
                    json.loads(line)
                    for line in events_path.read_text().splitlines()
                    if line.strip()
                ]
                if events_path.exists()
                else []
            )
            for value in strings(events):
                marker = "HEPTA_RBE_CREDENTIAL_FILE="
                if value.startswith((marker, "--client_env=" + marker)):
                    paths.append(value.split(marker, 1)[1])
            outputs = [
                {
                    "path": str(path.relative_to(evidence)),
                    "bytes": path.stat().st_size,
                    "sha256": sha(path),
                    "sentinel_occurrences": sum(
                        path.read_bytes().count(value.encode()) for value in canaries
                    ),
                }
                for path in evidence.rglob("*")
                if path.is_file()
            ]
            calls = peer.calls[first:]
            passed = (
                process.returncode == 34
                and not timed_out
                and any(event.get("lastMessage") is True for event in events)
                and [call["method"] for call in calls] == expected_methods
                and all(
                    call["expected_headers_match"] and call["tls"] for call in calls
                )
                and len(own_logs) == 1
                and not any(output["sentinel_occurrences"] for output in outputs)
                and b"credential transport fixture intentionally does not execute actions"
                in stderr
            )
            record = {
                "case": case,
                "passed": passed,
                "host": host,
                "calls": calls,
                "bazel_exit_code": process.returncode,
                "timed_out": timed_out,
                "deadline_seconds": 180,
                "elapsed_seconds": time.monotonic() - started,
                "outputs": outputs,
                "jvm_log": own_logs[0].name if len(own_logs) == 1 else None,
            }
            records.append(record)
            (evidence / "receipt.json").write_text(json.dumps(record, indent=2) + "\n")
            print(
                json.dumps({"case": case, "passed": passed, "calls": len(calls)}),
                flush=True,
            )
            if timed_out:
                break
    finally:
        server.stop(0).wait()
        (tls / "key.pem").unlink()
    paths = sorted(set(paths))
    cleanup = len(paths) == 4 and all(not Path(path).parent.exists() for path in paths)
    passed = (
        len(records) == 4
        and all(record["passed"] for record in records)
        and cleanup
        and len({record["jvm_log"] for record in records}) == 4
    )
    receipt = {
        "schema": "hepta.windows-api-transport-native.v1",
        "passed": passed,
        "bazel_sha256": BAZEL_SHA256,
        "source_hashes": sources,
        "cases": records,
        "credential_directories_removed": cleanup,
        "credential_files": paths,
        "same_output_user_root": True,
        "batch_supplied_by_fixture": False,
        "qualification_flag_present": "HEPTA_BUILDBUDDY_WINDOWS_HELPER" in environment,
        "credential_helper_cache_duration_override": False,
        "production_rpcs": False,
        "real_credentials_used": False,
        "operator_workload_qualified": False,
    }
    (root / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"passed": passed, "evidence": str(root)}), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
