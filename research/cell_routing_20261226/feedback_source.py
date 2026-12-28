"""Read in-memory only. Export numerical comparison values from the prior Rust run."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import struct
import sys
import zipfile

ARCHIVE="e56a4860396eeecd734c4a9182ba8fa6e0c9e507fdf28cf2a26db690ec3ef425"
MANIFEST="f92a18786a0f72cb8a5bc8c14aee46c8ccb1a02cc4864aa4ebacb3193f870313"
PROTOCOL="5968058fa686703ca9718731b7e494ef5ccd1b2aa3d2ded954f2b196b58e0057"
COMMIT="37c0f226bf80182f47ebef9dff6f50e055f579da"
SOURCE="90d738c7cf4bbf9f4f8fb8d4f0aa1100e1597ebd"
API="02690b6b74aa445ff540759b8cbbbbdf504adf5b"


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def read(folder):
    parts=json.loads((folder/"PARTS.json").read_bytes())
    content=bytearray()
    check(len(parts["parts"])==3,"parts")
    for j,r in enumerate(parts["parts"],1):
        name=f"EVIDENCE.zip.part-{j:03d}"
        check(name==r["name"] and len(content)==r["offset"],"part position")
        b=(folder/name).read_bytes()
        check(len(b)==r["bytes"] and digest(b)==r["sha256"],"part")
        content.extend(b)
    check(len(content)==parts["archive"]["bytes"]==11033001 and
          digest(content)==parts["archive"]["sha256"]==ARCHIVE,"archive")
    with zipfile.ZipFile(BytesIO(content)) as z:
        raw=z.read("ARCHIVE_MANIFEST.json")
        check(digest(raw)==MANIFEST,"manifest")
        index=json.loads(raw)
        check(index["source_commit"]==SOURCE,"run source")
        members={r["path"] for r in index["members"]}
        check(len(members)==len(index["members"])==len(z.namelist())-1
              and members|{"ARCHIVE_MANIFEST.json"}==set(z.namelist()),"inventory")
        for r in index["members"]:
            b=z.read(r["path"])
            check(len(b)==r["bytes"] and digest(b)==r["sha256"],"member")
        return compare(z,len(members))


def compare(z,n):
    root="actual-run/cases/caller/"
    finish=json.loads(z.read("actual-run/FINISH.json"))
    result=z.read("actual-run/cases/RESULT.json")
    check(finish["status"]=="passed" and digest(result)==finish["result_sha256"] and
          finish["protocol_sha256"]==PROTOCOL and finish["all_nested_rust_exits_confirmed"]
          and not finish["live_feedback_owner_present"] and finish["hia_native_calls"]==0,"run")
    records=[]
    for path in sorted(p for p in z.namelist() if p.startswith(root) and p.endswith(".INPUT.json")):
        record=json.loads(z.read(path))
        label=record["label"]
        check(path==root+label+".INPUT.json" and record["coupling"]=="1" and
              not record["cell_dispatch_authorized"] and not record["actual_trajectory"],"request")
        folder=root+"builder/"+label+"/"
        model=z.read(folder+"initial.artifact.bin")
        query=z.read(folder+"initial.query.bin")
        check(model==z.read(folder+"rust/initial.artifact.bin") and
              digest(model)==record["artifact_digest"] and digest(query)==record["query_digest"] and
              query==bytes(record["query_bytes"])==struct.pack("<8h",*record["encoded_q12"]),"input")
        rust=json.loads(z.read(folder+"rust/RESULT.json"))
        counts=rust["counters"]
        for kind in ("artifact_from_bytes","port_from_bytes","raw_predict_q12"):
            check(counts[kind]==dict(requests=1,returns=1,successes=1),"API")
        evidence=json.loads(z.read(root+label+".RUST_ORIGIN.raw"))
        answer=rust["outcome"]
        check(evidence==json.loads(answer["origin"]["body_json"]) and
              evidence["declared_api_source_commit"]==API and answer["status"]=="initial_ready" and
              evidence["projection"]["clipped_q24"]==answer["drive_q24"] and
              not answer["owner_adoption_authorized"],"original result")
        records.append(dict(label=label,model=model.hex(),state=record["state_q24"],
                            words=record["encoded_q12"],logits=evidence["readout"]["logits_q24"],
                            bits=evidence["readout"]["value"],drive=answer["drive_q24"],
                            diagnostic_rejection=record["diagnostic_rejected_feedback"]))
    check([r["label"] for r in records]==[f"F{c:02d}.{i:02d}" for c,q in
          [(1,2),(3,2),(5,4)] for i in range(q)],"cases")
    return dict(archive=ARCHIVE,delivery=COMMIT,source=SOURCE,api=API,members=n,rust=records)


if __name__=="__main__":
    print(json.dumps(read(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
