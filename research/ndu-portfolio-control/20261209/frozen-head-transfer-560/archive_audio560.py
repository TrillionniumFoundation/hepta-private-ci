"""Package all raw encoded outputs without duplicate physical bytes inside individual archives."""
import csv, hashlib, io, json, os, sys, tarfile
from pathlib import Path
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def save(p,x):
    with p.open("x") as f:json.dump(x,f,indent=2,sort_keys=True);f.write("\n")
def seal(p,items):
    items=sorted(items)
    refs={}
    with tarfile.open(p,"x:xz",preset=3) as a:
        for n,f in items:
            b=f.read_bytes();k=hashlib.sha256(b).hexdigest();assert n not in refs
            ti=tarfile.TarInfo(n);ti.size=len(b);ti.mode=0o644;a.addfile(ti,io.BytesIO(b));refs[n]=k
    with tarfile.open(p) as a:
        obs={m.name:hashlib.file_digest(a.extractfile(m),"sha256").hexdigest() for m in a}
    assert obs==refs and len(obs)==len(items)
    return dict(name=p.name,sha256=sha(p),bytes=p.stat().st_size,members=len(items))
def main(src,root,price,out):
    assert read(price/"INDEPENDENT.json")["status"]=="passed";out.mkdir()
    compact=[("source/"+n,src/n) for n in ("AUDIO560_PLAN.json","emit_audio560.py","price_audio560.py","review_audio560.py","archive_audio560.py")]
    compact.extend(("raw/"+n,root/n) for n in ("RESULT.json","PLAN.json","POSTERIOR.json","TARGETS.json","targets.npz"))
    compact.extend(("pricing/"+f.name,f) for f in price.iterdir() if f.is_file())
    rows=[];used=set();size=0
    target={h for row in read(root/"TARGETS.json") for h in row.values()}
    for i0 in range(0,560,40):
        it=[];media=set(target) if i0==0 else set()
        for i in range(i0,i0+40):
            stem=f"group-{i:03d}";grp=root/"groups"/stem
            for f in grp.iterdir():it.append(("raw/groups/"+stem+"/"+f.name,f))
            f=root/"original-index"/(stem+".json");it.append(("raw/original-index/"+f.name,f))
            old=read(grp/"ORIGINS.json")
            for row in old["paths"]:
                if "new_media" in row:media.update(row["old_media"].values());media.update(row["new_media"].values())
        for h in sorted(media-used):it.append(("raw/media/"+h,root/"media"/h))
        used|=media
        rows.append(seal(out/f"original-and-crossed-media-{i0:03d}-{i0+39:03d}.tar.xz",it))
    assert used=={p.name for p in (root/"media").iterdir()}
    save(out/"SOURCE_PAYLOAD_FILES.json",rows)
    compact.append(("SOURCE_PAYLOAD_FILES.json",out/"SOURCE_PAYLOAD_FILES.json"))
    pack=seal(out/"FROZEN_ENCODER_BY_AUDIO_560_COMPACT.tar.xz",compact)
    save(out/"MANIFEST.json",{"portable":True,"command":"From the combined extracted root: python source/price_audio560.py raw pricing-again, then python source/review_audio560.py raw pricing-again copied-independent.json. Torch is needed only for re-emitting from upstream raw decoder packets, not for the independent reprice.","metadata":pack,"full_source_material":rows,"unique_media":len(used),"all_reopened_and_members_SHA_matched":True})
    print(json.dumps(read(out/"MANIFEST.json")),flush=True)
if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))
