"""One public-only environment diagnostic, with no model or scientific input."""
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import signal
import socket
import sys
import sysconfig
import time
import urllib.error
import urllib.parse
import urllib.request

URLS = (
    ("original_public_source_bundle", "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/0dd796093e677ca1d522705def844c51f1bbcc1b/qualification/wsp_renewal_upper_cloud_20261130/SOURCE_BUNDLE.json"),
    ("original_cp313_numpy_wheel", "https://files.pythonhosted.org/packages/f5/10/ca162f45a102738958dcec8023062dad0cbc17d1ab99d68c4e4a6c45fb2b/numpy-2.3.5-cp313-cp313-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl"),
)


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    if len(raw) > 65536:
        raise ValueError("bounded public metadata")
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def fail_alarm(_number, _frame):
    raise TimeoutError("fixed environment phase deadline")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def dns(host):
    rows = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    return dict(answer_count=len(rows), address_families=sorted({int(row[0]) for row in rows}),
                addresses_not_exported=True)


def head(url):
    opener = urllib.request.build_opener(NoRedirect())
    request = urllib.request.Request(url, method="HEAD", headers={"Accept-Encoding": "identity"})
    with opener.open(request, timeout=5) as response:
        if response.geturl() != url:
            raise ValueError("fixed URL changed")
        return dict(status=response.status, content_length=response.headers.get("Content-Length"),
                    content_type=response.headers.get("Content-Type"), body_bytes_read=0)


def run(root, resolver=dns, requester=head):
    root = Path(root); started = time.monotonic(); records = []
    resource.setrlimit(resource.RLIMIT_CPU, (8, 10))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, fail_alarm)
    packages = ("numpy", "scipy", "torch", "transformers", "tokenizers", "safetensors", "huggingface_hub")
    package_versions = {}
    for name in packages:
        try:
            package_versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            package_versions[name] = None
    identity = dict(python=sys.version, executable_basename=Path(sys.executable).name,
                    implementation=sys.implementation.name, cache_tag=sys.implementation.cache_tag,
                    soabi=sysconfig.get_config_var("SOABI"), machine=platform.machine(),
                    libc=list(platform.libc_ver()), byteorder=sys.byteorder,
                    package_versions=package_versions, numpy_distribution=package_versions["numpy"],
                    numpy_imported="numpy" in sys.modules,
                    inspected_packages_imported={name: name in sys.modules for name in packages})
    save(root / "ENVIRONMENT_IDENTITY.json", identity)
    try:
        for label, url in URLS:
            host = urllib.parse.urlparse(url).hostname
            for operation, function, argument in (("DNS", resolver, host), ("HEAD", requester, url)):
                remaining = 40 - (time.monotonic() - started)
                if remaining <= 0:
                    raise TimeoutError("whole environment child40wall")
                index = len(records)
                row = dict(index=index, label=label, hostname=host, operation=operation,
                           url=url, status="STARTED", retries=0, body_bytes_read=0)
                save(root / (f"PHASE_{index:02d}_STARTED.json"), row)
                phase_start = time.monotonic()
                signal.setitimer(signal.ITIMER_REAL, min(8, remaining))
                try:
                    row["observation"] = function(argument); row["status"] = "OBSERVED"
                except Exception as exc:
                    row["status"] = "FAILED"
                    row["error"] = dict(type=type(exc).__name__, message=str(exc)[:2048],
                                        errno=getattr(exc, "errno", None))
                finally:
                    signal.setitimer(signal.ITIMER_REAL, 0)
                    row["wall_seconds"] = time.monotonic() - phase_start
                    records.append(row)
                    save(root / (f"PHASE_{index:02d}_RESULT.json"), row)
        status = "ALL_FOUR_PLANNED_OBSERVATIONS_RECORDED"
        error = None
    except BaseException as exc:
        status = "INCOMPLETE"
        error = dict(type=type(exc).__name__, message=str(exc)[:2048])
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        result = dict(schema="hepta-public-kaggle-environment-result-v1", status=status,
                      identity=identity, phases=records, error=error, new_worlds=0,
                      entropy_draws=0, model_calls=0, numpy_imports=0, private_input_files=0,
                      dependency_payload_downloads=0, process_children_started=0,
                      process_cpu_prefix_seconds=usage.ru_utime + usage.ru_stime,
                      wall_prefix_seconds=time.monotonic() - started,
                      scope="Public DNS and HEAD observations only; no inference about an earlier execution",
                      cost_tail="Final metadata write and interpreter exit accounted by parent wait4")
        save(root / "ENVIRONMENT_RESULT.json", result)
    return result


if __name__ == "__main__":
    run(Path(sys.argv[1]))
