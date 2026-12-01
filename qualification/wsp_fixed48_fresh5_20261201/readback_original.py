# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Read the one completed public Fresh5 control artifact; never import tests or science."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
SOURCE = "c4f8f2ce27279885ed9677a25529c2bc8fdd0980"
RUN, ARTIFACT = 46575095132, 15451793177
EXPECTED = dict(bytes=525491, sha256="e4fb23adcbd845bc28b8430d1ff1485ac7d92f3e1395ce61b6128be4f595a97d")
PLAN = dict(bytes=7577, sha256="6e5fc92f50b0c34db221af29277a14cc81dfbc5518b3932eec045ac2bfabca42")
CONTROL = dict(bytes=901, sha256="f4b5a7555888e61646e4c3b79dadb7ec033ca3144f795080cfc792ad844f8433")
STREAMS = {
    "STDOUT.log": dict(bytes=954, sha256="fda8da231efa574f062a61e3d0981fefa87a575d07c001175124c4f57e1e52f5"),
    "STDERR.log": dict(bytes=726, sha256="28f6d510ca37e3a003c0ad16228928069755931cdaf11c788b14f810b0a62a66"),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def emit(value):
    print(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def get(url, token=None, cap=1 << 20, redirect=False):
    headers = {"Accept-Encoding": "identity", "User-Agent": "hepta-fresh5-original-byte-readback-v1"}
    if token is not None:
        require(urllib.parse.urlsplit(url).netloc == "api.github.com", "credential host")
        headers.update(Authorization="Bearer " + token, Accept="application/vnd.github+json",
                       **{"X-GitHub-Api-Version": "2022-11-28"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    request = urllib.request.Request(url, headers=headers)
    try:
        response = opener.open(request, timeout=15)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        if redirect:
            require(response.status == 302, "one original artifact redirect")
            location = response.headers["Location"]
            parsed = urllib.parse.urlsplit(location)
            require(parsed.scheme == "https" and parsed.hostname and parsed.port in (None, 443)
                    and parsed.username is None and parsed.password is None
                    and any(parsed.hostname.endswith(s) for s in
                            (".blob.core.windows.net", ".actions.githubusercontent.com")), "delivery authority")
            return location
        require(response.status == 200 and response.headers.get("Content-Encoding") in (None, "identity"),
                "exact artifact metadata/body transport")
        raw = response.read(cap + 1)
        require(len(raw) <= cap, "bounded transport body")
        return raw


def members(raw):
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        require(len(infos) <= 512 and len({i.filename for i in infos}) == len(infos), "unique ZIP inventory")
        total = 0
        for info in infos:
            path = PurePosixPath(info.filename)
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in info.filename
                    and not info.flag_bits & 1 and stat.S_IFMT(info.external_attr >> 16)
                    in (0, stat.S_IFREG, stat.S_IFDIR), "regular bounded ZIP")
            if info.is_dir():
                require(info.file_size == 0, "empty ZIP directory")
                continue
            total += info.file_size
            require(info.file_size <= 32 << 20 and total <= 64 << 20, "expanded ZIP cap")
            body = archive.read(info)  # Reads the whole original member and verifies its CRC.
            require(len(body) == info.file_size, "whole original member")
            result[info.filename] = body
    return result


def frames(kind, name, raw):
    identity = pin(raw)
    for offset in range(0, max(1, len(raw)), 8192):
        emit(dict(schema="hepta-fresh5-readback-frame-v1", kind=kind, name=name, offset=offset,
                  complete=identity, chunk_base64=base64.b64encode(raw[offset:offset+8192]).decode()))


def main():
    start, cpu = time.monotonic(), time.process_time()
    record = dict(schema="hepta-fresh5-original-public-artifact-readback-v1", complete=False,
        original_run=RUN, original_source=SOURCE, artifact=ARTIFACT, expected_archive=EXPECTED,
        new_controls=0, new_science=0, new_model_calls=0, new_DP_calls=0, new_entropy=0,
        original_qualification_runs=0, original_API_actor_fields_published=False, error=None)
    try:
        require(sys.dont_write_bytecode and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
                and os.environ.get("GITHUB_RUN_NUMBER") == "1", "one new readback only")
        resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        def alarm(*_):
            raise TimeoutError("fixed sixty second readback wall cap")
        signal.signal(signal.SIGALRM, alarm)
        signal.alarm(60)
        plan_raw = (HERE / "PUBLIC_CONTROL_PLAN.json").read_bytes()
        require(pin(plan_raw) == PLAN, "original public control plan bytes")
        plan = json.loads(plan_raw)
        token = os.environ.pop("GITHUB_TOKEN")
        api = "https://api.github.com/repos/" + REPOSITORY
        run_raw = get(api + "/actions/runs/" + str(RUN), token)
        run = json.loads(run_raw)
        require(run["id"] == RUN and run["head_sha"] == SOURCE and run["run_attempt"] == 1
                and run["run_number"] == 1 and run["status"] == "completed"
                and run["conclusion"] == "success", "original official terminal")
        meta_raw = get(api + "/actions/artifacts/" + str(ARTIFACT), token)
        meta = json.loads(meta_raw)
        require(meta["id"] == ARTIFACT and meta["name"] == "fresh5-four-public-controls"
                and meta["workflow_run"]["id"] == RUN and meta["workflow_run"]["head_sha"] == SOURCE
                and meta["size_in_bytes"] == EXPECTED["bytes"]
                and meta["digest"] == "sha256:" + EXPECTED["sha256"] and meta["expired"] is False,
                "exact original artifact identity")
        location = get(api + "/actions/artifacts/" + str(ARTIFACT) + "/zip", token, redirect=True)
        token = None
        raw = get(location, cap=EXPECTED["bytes"])
        require(pin(raw) == EXPECTED, "complete original ZIP bytes")
        frames("archive", "ORIGINAL.zip", raw)
        data = members(raw)
        require(len(data) == 347, "original upload declared 347 regular files")
        result = json.loads(data["CONTROL_RESULT.json"])
        require(pin(data["CONTROL_RESULT.json"]) == CONTROL, "original complete result")
        require(result["status"] == "PASS" and result["tests_run"] == 4
                and result["failures"] == result["errors"] == 0
                and result["controls"] == plan["controls"], "original four controls")
        require(all(result["counts"][key] == 0 for key in plan["zero_real_work_counters"]),
                "original zero scientific work")
        require(result["counts"]["physical_checkpoint_acks"] == 1376
                and result["counts"]["physical_worlds_committed"] == 32, "original retained fixture counts")
        admission = json.loads(data["SOURCE_ADMISSION.json"])
        require(admission == dict(status="COMPLETE", sources=plan["source_files"], private_input_paths=0),
                "original source closure admission")
        external = json.loads(data["EXTERNAL_WAIT.json"])
        require(external["status"] == "PASS" and external["exit_code"] == 0
                and external["plan"] == PLAN and external["control_result"] == CONTROL
                and all(external[key] is True for key in
                        ("child_reaped", "child_cost_complete", "cleanup_certain")), "original complete wait4/ECHILD")
        require(external["science_calls"] == 0 and external["numeric_or_provider_qualification"] is False
                and external["original_controls_repeated"] is False, "finite interface-only scope")
        require(external["streams"] == STREAMS
                and all(pin(data[name]) == expected for name, expected in STREAMS.items()), "whole original streams")
        require(json.loads(data["STDOUT.log"]) == result, "stdout and immutable result agree")
        safe = json.loads(data["SAFE_TO_PACKAGE.json"])
        require(safe["safe"] is True and safe["child_reaped"] is True
                and safe["original_controls_repeated"] is False, "original publication gate")
        record.update(regular_files=len(data),
            members={name: pin(body) for name, body in sorted(data.items())},
            original_api_whole_pins=dict(run=pin(run_raw), artifact=pin(meta_raw)),
            original_control_costs=dict(waited_child_cpu=external["waited_cpu_seconds"],
                observer_cpu_before_final=external["observer_cpu_before_final"],
                external_wall_before_final=external["wall_before_final"]),
            scientific_qualification=False, private_provider_qualification=False)
        # The original artifact contains only the manufactured public control.
        # Emit the one ZIP, plus small receipts; no test/science module is imported.
        for name in ("CONTROL_RESULT.json", "SOURCE_ADMISSION.json", "EXTERNAL_WAIT.json",
                     "SAFE_TO_PACKAGE.json", "STDOUT.log", "STDERR.log"):
            frames("receipt", name, data[name])
        record["complete"] = True
    except BaseException as error:
        record["error"] = dict(type=type(error).__name__,
            message_sha256=hashlib.sha256(str(error).encode()).hexdigest())
    finally:
        signal.alarm(0)
        record.update(readback_self_cpu_seconds=time.process_time()-cpu,
            wall_before_final_receipt=time.monotonic()-start,
            final_encoding_upload_exit_tail="UNKNOWN",
            cost_scope="New transport and byte-validation only; separate from completed original controls.")
        emit(record)
    return 0 if record["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
