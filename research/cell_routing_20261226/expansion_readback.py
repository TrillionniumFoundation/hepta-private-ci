"""Read the pinned HMCELL3 delivery, including the original failed collector. Do not execute it."""
from collections import Counter,defaultdict
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree
from zipfile import ZipFile

ARCHIVE="8015c5b62e670bfe030856da3ccbfdb88d8fd453855cc61b01ccc179b9d7821d"
MANIFEST="1870b1157374444b06e795bb46b7a45d0a4fb0ca7044d6a08b3c28e49ee96b59"
DELIVERY="f25358f75d7b4cf86392f085b89b282240070d24"
HEAD="8a049a820b2d01819b6d40588c2ef4c8c2ffe5ed"
TESTED="38364b5f0abfc530a8bbcb5f0f62532a83042a3c"
GATE="originals/gate-v1/"


def require(ok,detail):
    if not ok:
        raise ValueError(detail)


def same(content,row):
    return len(content)==row["bytes"] and sha256(content).hexdigest()==row["sha256"]


def get_archive(folder):
    index=json.loads((folder/"PARTS.json").read_bytes())
    parts=index["parts"]
    require(len(parts)==6,"part count")
    contents=bytearray()
    for j,z in enumerate(parts,1):
        name=f"EVIDENCE.zip.part{j:03d}"
        require(z["name"]==name and z["offset"]==len(contents),"part position")
        b=(folder/name).read_bytes()
        require(same(b,z),"transport")
        contents.extend(b)
    require(same(contents,index["archive"]) and len(contents)==21276030 and
            sha256(contents).hexdigest()==ARCHIVE,"zip")
    return ZipFile(io.BytesIO(contents))


def inventory(folder,archive):
    raw=gzip.decompress((folder/"ARCHIVE_MANIFEST.json.gz").read_bytes())
    require(sha256(raw).hexdigest()==MANIFEST and archive.read("ARCHIVE_MANIFEST.json")==raw,"manifest")
    obj=json.loads(raw)
    names=archive.namelist()
    expected={row["member"] for row in obj["files"]}
    require(len(names)==len(set(names))==len(expected)+1 and
            expected|{"ARCHIVE_MANIFEST.json"}==set(names),"coverage")
    total=0
    for record in obj["files"]:
        data=archive.read(record["member"])
        require(same(data,record),"payload")
        total+=len(data)
    require(total==obj["payload_bytes"] and obj["payload_files"]==len(expected)==len(obj["files"]),"totals")
    bind=json.loads(archive.read("SOURCE_BINDING.json"))
    require(bind["source_head"]==obj["source_head"]==HEAD and
            bind["tested_head"]==obj["tested_head"]==TESTED,"revision")
    for row in bind["source_files"]:
        require(same(archive.read("source-final/"+row["path"]),row),"final source")
    return dict(payload_files=len(expected),payload_bytes=total,final_files=len(bind["source_files"]))


def check_status(log,names,required):
    status=defaultdict(list)
    pattern=r"\s*PASS\s+\[[^\]]+\]\s+\(\s*(\d+)/338\)\s+codex-hepta-neuron\s+(\S+)\s*"
    for line in log.splitlines():
        match=re.fullmatch(pattern,line)
        if match:
            status[match[2]].append(int(match[1]))
    require(set(status)==names,"ordinary cases")
    require(all(len(set(x))==1 for x in status.values()) and
            {x[0] for x in status.values()}==set(range(1,339)),"ordinal")
    require(all(len(status[x])==2 for x in required),"control status count")
    require(not re.search(r"(?m)^\s*(TRY [2-9]|RETRY|FAIL |FLAKY|TIMEOUT)",log),"retry")
    return sum(len(v) for v in status.values())


def read_gate(archive):
    def row(name):
        return json.loads(archive.read(GATE+name+".json"))
    start,finish=row("START"),row("FINISH")
    require(finish["accepted"] is False and finish["failure"]["type"]=="ValueError" and
            finish["command"]["exit_code"]==0 and finish["source_commit"]==TESTED,"gate")
    names=set(start["required_controls"])
    require(len(names)==len(start["required_controls"])==52,"required")
    spec=json.loads(archive.read(next(n for n in archive.namelist()
                    if n.startswith("originals/source-freeze-v1/source/") and n.endswith("/CONTROLS_V1.json"))))
    controls={z["test"]:z["id"] for z in spec["controls"]}
    require(len(controls)==12 and set(controls)<=names,"control names")
    xml=archive.read(GATE+"junit.xml")
    require(same(xml,row("JUNIT_BINDING")["current"]),"test report")
    root=ElementTree.fromstring(xml)
    cases=list(root.iter("testcase"))
    seen={x.attrib["name"] for x in cases}
    require(len(cases)==len(seen)==338 and names<=seen,"test names")
    require(all(x.attrib["classname"]=="codex-hepta-neuron" and
                all(c.tag not in ("flakyFailure","flakyError","rerunFailure","rerunError",
                                   "failure","skipped","error") for c in x) for x in cases),"outcomes")
    log=archive.read(GATE+"command/stderr.log")
    require(same(log,finish["command"]["stderr"]),"stderr")
    displays=check_status(log.decode(),seen,controls)
    first=Counter()
    expected={c["id"]:c["expected_calls"] for c in spec["controls"]}
    used=set()
    for item in row("COMPLETE_ORIGINAL_TRACES"):
        start=item["byte_offset"]
        raw=log[start:start+item["byte_length"]]
        require(item["stream"]=="stderr" and sha256(raw).hexdigest()==item["raw_sha256"] and
                raw.decode()==item["raw_line_utf8"],"location")
        prefix,text=raw.decode().split(" ",1)
        obj=json.loads(text)
        require(prefix=="HEPTA_MEMORY_FEATURE_EXPANSION_CONTROL_V1" and obj==item["value"],"frame")
        name=obj["control"]
        counts=obj["trace"]["counts"]
        require(name==obj["trace"]["control"] and name not in used and counts==expected[name],"calls")
        used.add(name)
        first.update({k:v["completed"] for k,v in counts.items()})
    require(used==set(expected) and dict(first)==spec["expected_first_attempt_totals"],"total calls")
    return dict(ordinary=len(seen),required=len(names),controls=len(used),displays=displays,
                nested_completed=dict(first),original_accepted=finish["accepted"],
                original_child=finish["command"]["exit_code"],report_sha256=sha256(xml).hexdigest())


def run(folder):
    with get_archive(folder) as archive:
        return dict(archive=ARCHIVE,manifest=MANIFEST,delivery=DELIVERY,final=HEAD,tested=TESTED,
                    inventory=inventory(folder,archive),gate=read_gate(archive))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
