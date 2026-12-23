"""Fixed offline cases; no network or installed distribution is used."""
import hashlib
import io
import json
import time

NVIDIA_PLAN = [
    ("exact_fixed_selection", None), ("normalized_name", None),
    ("missing_tags", "installed_wheel_tag_metadata"),
    ("wrong_wheel_version", "installed_wheel_tag_metadata"),
    ("cpython_tag", "fixed_nvidia_exact_installed_tags"),
    ("platform_tag", "fixed_nvidia_exact_installed_tags"),
    ("extra_tag", "fixed_nvidia_exact_installed_tags"),
    ("other_version", "one_exact_official_wheel_no_trial_fallback"),
    ("other_nvidia_package", "one_exact_official_wheel_no_trial_fallback"),
    ("ordinary_pypi_unchanged", None),
    ("ambiguous_pypi", "one_exact_official_wheel_no_trial_fallback"),
    ("wrong_pypi_version", "official_exact_distribution_version"),
    ("exact_nvidia_url", None), ("other_nvidia_url", "fixed_official_https_authority"),
    ("http_nvidia", "fixed_official_https_authority"),
    ("nvidia_query", "fixed_official_https_authority"),
    ("lookalike_host", "fixed_official_https_authority"),
    ("original_pypi_host", None), ("complete_wheel_record", None),
    ("changed_wheel_bytes", "official_complete_wheel_sha256"),
]


def need(ok, code):
    if not ok:
        raise AssertionError(code)


class Dist:
    def __init__(self, name="nx-cugraph-cu13", version="26.6.0", tags=("py3-none-any",), wheel="1.0"):
        self.metadata, self.version = {"Name": name}, version
        self.raw = "Wheel-Version: " + wheel + "\n" + "".join("Tag: " + tag + "\n" for tag in tags)

    def read_text(self, name):
        need(name == "WHEEL", "fixture_reads_only_wheel")
        return self.raw


class Response(io.BytesIO):
    status = 200

    def __init__(self, raw, url):
        super().__init__(raw)
        self.url = url
        self.headers = {"Content-Length": str(len(raw)), "Content-Encoding": "identity"}

    def geturl(self):
        return self.url


class Opener:
    def __init__(self, raw):
        self.raw, self.calls = raw, []

    def open(self, request, timeout):
        need(0 < timeout <= 30, "bounded_mock_timeout")
        self.calls.append(request.full_url)
        return Response(self.raw, request.full_url)


def ordinary_json(dist, count=0, wrong_version=False):
    item = {"url": "https://files.pythonhosted.org/fixed.whl", "digests": {"sha256": "a" * 64},
            "filename": "example_dist-1.0-py3-none-any.whl", "size": 3,
            "packagetype": "bdist_wheel"}
    return json.dumps({"info": {"name": dist.metadata["Name"],
                      "version": "wrong" if wrong_version else dist.version},
                       "urls": [item] * count}).encode()


def run(module, fixture, output, record):
    raw = fixture.read_bytes()
    need(len(raw) == 153298 and hashlib.sha256(raw).hexdigest() ==
         "9c54b70dc34ed4c75a9cf9565c64e227d18aa69a28c32334e13524b8d7e108ef",
         "frozen_official_wheel_fixture")
    for index, (name, expected_error) in enumerate(NVIDIA_PLAN):
        start_wall, start_cpu = time.monotonic_ns(), time.process_time_ns()
        result = {"group": "nvidia", "index": index, "name": name,
                  "expected_error": expected_error, "passed": False, "network_calls": 0}
        events = []
        verifier = module.OfficialWheels(output / ("nvidia_%02d" % index),
                                         time.monotonic() + 30, events.append)
        try:
            dist = Dist()
            if name == "normalized_name":
                dist = Dist("NX_CUGRAPH.CU13")
            elif name == "missing_tags":
                dist = Dist(tags=())
            elif name == "wrong_wheel_version":
                dist = Dist(wheel="2.0")
            elif name == "cpython_tag":
                dist = Dist(tags=("cp313-cp313-any",))
            elif name == "platform_tag":
                dist = Dist(tags=("py3-none-linux_x86_64",))
            elif name == "extra_tag":
                dist = Dist(tags=("py3-none-any", "py2-none-any"))
            elif name == "other_version":
                dist = Dist(version="26.6.1")
            elif name == "other_nvidia_package":
                dist = Dist(name="pylibcugraph-cu13")
            elif name in ("ordinary_pypi_unchanged", "ambiguous_pypi", "wrong_pypi_version"):
                dist = Dist(name="example-dist", version="1.0")
            queried = []
            def metadata(url, maximum):
                queried.append(url)
                return ordinary_json(dist, 2 if name == "ambiguous_pypi" else
                                     int(name in ("ordinary_pypi_unchanged", "wrong_pypi_version")),
                                     name == "wrong_pypi_version")
            verifier._small = metadata
            if index < 12:
                selected = verifier.select(dist)
                result["selected"] = selected
                if index < 2:
                    need(not queried and selected["sha256"] == module.NVIDIA_FIXED_WHEEL["sha256"] and
                         selected["installed_tags"] == ["py3-none-any"], "fixed_selection_exact")
                else:
                    need(len(queried) == 1 and queried[0].startswith("https://pypi.org/pypi/") and
                         selected["name"] == "example-dist", "old_pypi_route_preserved")
            elif index < 18:
                url = module.NVIDIA_FIXED_WHEEL["url"]
                url = {"other_nvidia_url": url.replace("26.6.0", "26.6.1"),
                       "http_nvidia": url.replace("https:", "http:"),
                       "nvidia_query": url + "?x=1",
                       "lookalike_host": url.replace("pypi.nvidia.com", "pypi.nvidia.com.invalid"),
                       "original_pypi_host": "https://pypi.org/pypi/example/1/json"}.get(name, url)
                fake = Opener(b"abc")
                verifier.opener = fake
                response, size, row = verifier._open(url, 3)
                response.close()
                need(size == 3 and len(fake.calls) == 1 and row["state"] == "headers_accepted",
                     "mock_header_path")
                result["mock_requests"] = fake.calls
            else:
                body = raw if name == "complete_wheel_record" else bytes([raw[0] ^ 1]) + raw[1:]
                fake = Opener(body)
                verifier.opener = fake
                admitted = verifier.record(dist)
                receipt = admitted["receipt"]
                need(receipt["full_sha_verified"] and receipt["bytes"] == len(raw) and
                     receipt["record_sha256"] ==
                     "f3ddadb3693dc4f16c9a1141c5d3cf36224e771893b5a156b3a2e29e8cbbe3cc",
                     "full_record_identity")
                need(admitted["rows"]["_nx_cugraph/_version.py"] ==
                     {"bytes": 783, "sha256":
                      "c3d0a0263ac16aee058f3b7481de3c6e677120a8981cca8ba60ee2d90c136903"},
                     "member_identity_from_official_record")
                need(len(fake.calls) == 1 and verifier.wire_bytes == 153298 and
                     len(verifier.cache) == 1, "full_download_accounting")
                result["receipt"] = receipt
            need(expected_error is None, "expected_rejection_missing")
            result["passed"] = True
        except BaseException as error:
            result.update(error_type=type(error).__name__, error=str(error))
            result["passed"] = type(error) is ValueError and str(error) == expected_error
        finally:
            result.update(elapsed_wall_ns=time.monotonic_ns() - start_wall,
                          elapsed_cpu_ns=time.process_time_ns() - start_cpu,
                          observed_requests=verifier.requests, mock_wire_bytes=verifier.wire_bytes,
                          emitted_events=events)
            record(result)
