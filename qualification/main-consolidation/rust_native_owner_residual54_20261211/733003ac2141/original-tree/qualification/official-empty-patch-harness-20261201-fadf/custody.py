"""Bind observed loaded files to original wheels, source, or retained runtime bytes."""
import hashlib
import json
from pathlib import Path

from bootstrap import identity
from fixed_inputs import REPOSITORY, read_frozen
from host_commands import require, save_json


def collect(work, output, before, host_tools):
    _, frozen = read_frozen()
    payloads = json.loads((work/"dependency-verification/INSTALLED_PAYLOADS.json").read_bytes())
    require(len(payloads)==6682,"same complete installed payload denominator")
    checked = {}
    for name,pin in payloads.items():
        raw = Path(name).read_bytes()
        require(identity(raw)=={key:pin[key] for key in ["bytes","sha256"]},"installed payload changed")
        checked[name] = identity(raw)
    save_json(output/"INSTALLED_PAYLOADS_AFTER.json",checked)
    objects = output/"runtime-files"
    objects.mkdir(mode=0o700)
    records = {}
    retained_bytes = 0
    report_paths = [output/"outer-code/FILES.json",output/"execution/loaded-code/FILES.json",
                    output/"execution/worker/loaded-code/FILES.json"]
    missing, reports = [], {}
    for path in report_paths:
        name = str(path.relative_to(output))
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            missing.append(name)
        else:
            reports[name] = json.loads(raw)
    all_files = dict(host_tools)
    for report in reports.values():
        for name,pin in report["files"].items():
            require(name not in all_files or all_files[name]==pin,"same loaded file across observations")
            all_files[name] = pin
    for name,pin in sorted(all_files.items()):
        path = Path(name)
        with path.open("rb") as handle:
            raw = handle.read(256*1024**2+1)
        require(identity(raw)==pin,"observed runtime/code file changed before retention")
        if name in checked:
            require(checked[name]==pin,"loaded payload must match original wheel binding")
            origin = {"kind":"fixed_original_wheel","package":payloads[name]["package"],
                      "member":payloads[name]["member"]}
        elif path.is_relative_to(work/"official-source"):
            relative = str(path.relative_to(work/"official-source"))
            blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
            require(blob==frozen["official"]["files"][relative]["git_blob"],"loaded official source")
            origin = {"kind":"original_official_source","relative":relative,"git_blob":blob}
        elif path.is_relative_to(REPOSITORY):
            relative = str(path.relative_to(REPOSITORY))
            require(before["files"].get(relative)==pin,"loaded owning source must be in actual snapshot")
            origin = {"kind":"candidate_source","relative":relative}
        else:
            target = objects/(pin["sha256"]+".bytes")
            if target.exists():
                require(target.read_bytes()==raw,"same retained runtime bytes")
            else:
                require(retained_bytes+len(raw)<=256*1024**2,"runtime retention byte bound")
                with target.open("xb") as handle:
                    handle.write(raw)
                retained_bytes += len(raw)
            origin = {"kind":"observed_host_runtime","retained_as":str(target.relative_to(output))}
        records[name] = {**pin,**origin}
    status = "OBSERVED_CODE_BYTES_PARTIAL" if missing else "OBSERVED_CODE_BYTES_BOUND"
    result = {"status":status,"required_report_count":len(report_paths),"missing_reports":missing,
              "installed_payloads_rechecked":len(checked),
              "loaded_reports":{name:{"modules":len(value["modules"]),"files":len(value["files"])}
                                for name,value in reports.items()},
              "files":records,"retained_runtime_bytes":retained_bytes,
              "scope":"Actual observed files, not attestation of the kernel, host services or all possible code paths"}
    save_json(output/"CODE_CUSTODY.json",result)
    return {"status":status,"missing_reports":missing,"files":len(records),
            "retained_runtime_bytes":retained_bytes}
