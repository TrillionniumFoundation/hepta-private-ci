"""Publish one verified, post-round-88 scientific milestone on the study branch."""
import argparse
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

REPO="TrillionniumFoundation/hepta-private-ci"
BRANCH="research/hcsn-stopped-voltage-telemetry-dec01"
DEST="qualification/hcsn_stopped_voltage_20261201/continuation/final.json"
ANCHOR_SHA="2d6c20b11da5a79d30e33e6cd0b735ce3d087b9b1f46ca01f80936ea76f092a1"
ANCHOR_MS=79_531_513
TARGET=ANCHOR_MS+72_900_000

def main(root):
    root=root.resolve(strict=True)
    area=root/"continuation-state"
    state=area/"telemetry-dec01-research"
    p=area/"extend-verified-science-81306b1f-v2.py"
    spec=importlib.util.spec_from_file_location("base_hcsn",p)
    outer=importlib.util.module_from_spec(spec);spec.loader.exec_module(outer)
    _,records=outer.load_helpers(area)
    loc=state/"verified.json"
    def end():
        return json.loads(loc.read_bytes()) if loc.is_file() else None
    result=outer.wait_for_event(state,end,"waiting_for_completed_scientific_work")
    lines,rows=records.read_journal(root)
    if records.sha(b"".join(lines[:88]))!=ANCHOR_SHA or sum(map(records.milliseconds,rows[:88]))!=ANCHOR_MS:
        raise ValueError("Unexpected scientific starting point")
    verified=records.verified_gate(root,lines,rows,TARGET)
    if verified is None or result["verification"]!=verified or result["net_accepted_ms"]!=verified["accepted_ms"]-ANCHOR_MS:
        raise ValueError("Full original evidence readback differed")
    outcome=dict(anchor=result["anchor"],target_ms=TARGET,additional_accepted_ms=result["net_accepted_ms"],
                 evidence_verification=verified,through_utc=rows[verified["crossing_round"]-1]["when"])
    data=(json.dumps(outcome,sort_keys=True,indent=2)+"\n").encode()
    endpoint="repos/"+REPO+"/contents/"+DEST
    gh="/opt/homebrew/bin/gh"
    def fetch():
        call=subprocess.run([gh,"api",endpoint+"?ref="+BRANCH],capture_output=True)
        if call.returncode:
            if b"404" in call.stderr: return None
            raise RuntimeError("Remote milestone lookup failed: "+call.stderr.decode()[-250:])
        return base64.b64decode(json.loads(call.stdout)["content"])
    current=fetch()
    if current is None:
        body=dict(message="Verify the new 20h15 of accepted HCSN investigation after round 88",
                  branch=BRANCH,content=base64.b64encode(data).decode())
        resp=subprocess.run([gh,"api","--method","PUT",endpoint,"--input","-"],
                            input=json.dumps(body).encode(),capture_output=True)
        if resp.returncode and fetch()!=data: raise RuntimeError("Original milestone upload failed")
    elif current!=data: raise ValueError("Existing remote milestone differs; preserving its contents")
    if fetch()!=data: raise ValueError("Remote bytes did not match original")
    print(json.dumps(dict(event="verified_and_published",additional_ms=result["net_accepted_ms"],
        sha256=hashlib.sha256(data).hexdigest(),round=verified["crossing_round"])),flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    main(ap.parse_args().root)
