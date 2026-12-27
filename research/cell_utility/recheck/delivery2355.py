"""Check staged source delivery against final bytes, without loading its code."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess as sp
import sys
from .stages2355 import ROOT,BEFORE,AFTER
from .verify import require

FINAL = '492a26d07dc47f50510e950271ec81ff6e18b05c'
PENULTIMATE = 'f3ecf2796a7c1080f9b2b4522f4b5b939e5d71e1'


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
    peer = json.loads(git("cat-file","blob",final["peer/PEER_REVIEW.json"]))
    index = json.loads(check("DELIVERY_INDEX.json",peer["source_index"]))
    manifest = json.loads(check("DELIVERY_MANIFEST.json",peer["source_manifest"]))
    check("DELIVERY_MANIFEST.json",index['manifest'])
    rows = manifest['payloads']
    require(rows==index['payloads'] and len(rows)==len({o['name'] for o in rows})==
            manifest['count']==index['payload_count']==53,"name set")
    require(manifest['source_only'] and manifest['new_science'] is None and
            peer['scientific_actual'] is None and not peer['production_adoption'],"scope")
    bodies = {o['name']:check(o['name'],o) for o in rows}
    n = sum(map(len,bodies.values()))
    require(n==manifest['bytes']==index['payload_bytes']==3216100,"body size")
    bundle = json.loads(bodies["SOURCE_BUNDLE.json"])
    entries = bundle["files"]+[bundle["freeze"]]
    names = {i['name'] for i in entries}
    require(len(names)==len(entries)==27,"nested")
    for i in entries:
        name = i["name"]
        require(bodies[name]==i["content"].encode(),"inline")
    progress = []
    for rev in (BEFORE,AFTER,PENULTIMATE,FINAL):
        snap = directory(rev)
        same = [p for p in bodies if snap.get(p)==final[p]]
        other = sorted(p for p in bodies if p in snap and p not in same)
        progress.append(dict(rev=rev,missing=len(bodies.keys()-snap.keys()),matched=len(same),
                             different=other,matched_bytes=sum(len(bodies[k]) for k in same)))
    return dict(progress=progress,index=final["DELIVERY_INDEX.json"],manifest=final["DELIVERY_MANIFEST.json"],
                parsed_json=sum(p.endswith('.json') for p in bodies),inline_bytes=sum(len(bodies[p]) for p in names),
                extra=sorted(final.keys()-bodies.keys()),executed=False,model_gain=None,production=False)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
