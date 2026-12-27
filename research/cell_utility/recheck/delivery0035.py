"""Check staged source delivery against final bytes, without loading its code."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess as sp
import sys
from .stages0035 import ROOT,A,B
from .verify import require

FINAL = '3d97e6a3cedc9bb2fcbdb94d5d0ce1ea154ecf47'
PENULTIMATE = '07209ccbb23627d14de1e1595d8b1b65a9b699a1'


def verify(repo):
    def git(*args):
        return sp.check_output(["git","--no-lazy-fetch","-C",repo,*args])
    def directory(rev):
        return {p.split(b'\t',1)[1].decode():p.split(b'\t',1)[0].split()[2].decode()
                for p in git("ls-tree","-zr",rev+":"+ROOT).split(b'\0') if p}
    final = directory(FINAL)
    def check(p,meta):
        obj = git("cat-file","blob",final[p])
        require(len(obj)==meta['bytes'] and sha256(obj).hexdigest()==meta['sha256'],"length or content")
        require(meta.get('blob_sha',meta.get('blob'))==final[p],"git identity")
        if p.endswith('.json'):
            json.loads(obj)
        return obj
    peer = json.loads(git("cat-file","blob",final["peer/INDEX.json"]))
    index = json.loads(check("DELIVERY_INDEX.json",peer["subject"]))
    manifest = json.loads(check("DELIVERY_MANIFEST.json",peer["subject_manifest"]))
    check("DELIVERY_MANIFEST.json",index['manifest'])
    rows = manifest['payloads']
    require(rows==index['payloads'] and len(rows)==len({o['name'] for o in rows})==
            manifest['count']==index['payload_count']==47,"name set")
    require(manifest['source_only'] and manifest['new_science_actual'] is None and
            all(v is None for v in index['actual'].values()) and not any(peer["execution"].values()),"scope")
    audit = json.loads(check("peer/MANIFEST.json",peer["manifest"]))
    require(audit["members"]==peer["members"] and audit["subject"]==peer["subject"] and
            len(audit["members"])==audit["payload_count"]==3 and audit["actual_execution"] is None,"peer")
    reviews = {"peer/"+m["name"]:check("peer/"+m["name"],m) for m in audit["members"]}
    require(sum(map(len,reviews.values()))==audit["payload_bytes"],"review bytes")
    bodies = {o['name']:check(o['name'],o) for o in rows}
    n = sum(map(len,bodies.values()))
    require(n==manifest['bytes']==index['payload_bytes']==3531168,"body size")
    bundle = json.loads(bodies["SOURCE_BUNDLE.json"])
    entries = bundle["files"]+[bundle["freeze"]]
    names = {i['name'] for i in entries}
    require(len(names)==len(entries)==26,"nested")
    for i in entries:
        name = i["name"]
        require(bodies[name]==i["content"].encode(),"inline")
    progress = []
    require(set(final)==set(bodies)|set(reviews)|{"DELIVERY_INDEX.json","DELIVERY_MANIFEST.json",
            "peer/MANIFEST.json","peer/INDEX.json","ROOT_SOURCE_REVIEW.json"},"scope")
    json.loads(git("cat-file","blob",final["ROOT_SOURCE_REVIEW.json"]))
    for rev in (A,B,PENULTIMATE,FINAL):
        snap = directory(rev)
        same = [p for p in bodies if snap.get(p)==final[p]]
        other = sorted(p for p in bodies if p in snap and p not in same)
        part = git("cat-file","blob",snap["SAVED_INPUTS.json"])
        require(bodies["SAVED_INPUTS.json"].startswith(part),"changed prefix")
        progress.append(dict(rev=rev,saved_bytes=len(part),missing=len(bodies.keys()-snap.keys()),matched=len(same),
                             different=other,matched_bytes=sum(len(bodies[k]) for k in same)))
    return dict(progress=progress,index=final["DELIVERY_INDEX.json"],manifest=final["DELIVERY_MANIFEST.json"],
                review_bytes=audit['payload_bytes'],bytes=n,parsed_json=sum(p.endswith('.json') for p in bodies),inline_bytes=sum(len(bodies[p]) for p in names),
                extra=sorted(final.keys()-bodies.keys()),executed=False,model_gain=None,production=False)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
