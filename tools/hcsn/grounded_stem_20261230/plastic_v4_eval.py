"""V4 local audit. Reports aggregates, lengths and bindings only. Never modifies the input paths."""
import argparse
import json
from pathlib import Path
from struct import unpack_from,pack
import subprocess
import zlib
if __package__:
    from . import plastic_v4_codec as c, plastic_v3_frames as local
else:
    import plastic_v4_codec as c, plastic_v3_frames as local

v=local.v
need=c.need
HERE=Path(__file__).resolve().parent
FILES=("plastic_v4_codec.py","plastic_v4_eval.py","plastic_v4_cold.rs","plastic_v4_build.py")


def reject(fn,what):
    try:
        fn()
    except ValueError:
        return 1
    raise AssertionError("accepted "+what)


def size_summary(costs):
    need(len(costs)==32,"groups")
    return dict(total=sum(costs),maximum=max(costs),minimum=min(costs),
                above_4x=sum(x>2432 for x in costs),maximum_ppm=local.ppm(max(costs),608))


def per_update(sizes,head):
    need(len(sizes)==96,"frames")
    return [sum(sizes[i:i+3])+336+head*int(i==0) for i in range(0,96,3)]


def comparisons(original,packed):
    # Baselines keep the full witness and charge all headers to the first operation.
    raw=per_update([len(b) for b in original],152)
    z=[]
    stripped=[]
    for i,frame in enumerate(original):
        compressed=zlib.compress(frame,9)
        need(zlib.decompress(compressed)==frame,"zlib")
        z.append(4+len(compressed))   # 32-bit bounded stream length
        if i%3==0:
            line=c.observation(frame[4:-32])
            need(frame[:-4137]+c.expand(line)+frame[-41:]==frame,"strip")
            stripped.append(len(frame)-4096+2+len(line)+1)
        else:
            stripped.append(1+len(frame))
    actual=per_update(list(map(len,packed)),160)
    return dict(raw=size_summary(raw),zlib_independent=size_summary(per_update(z,160)),
                json_without_padding=size_summary(per_update(stripped,160)),
                schema=size_summary(actual)),actual


def prefix_tests(raw,packed,j,w):
    prefix=c.MAGIC+j[:40]
    old=40
    rejected=0
    need(c.recover(prefix,w[:112],0)==j[:40],"initial state")
    for i,(a,b) in enumerate(zip(raw,packed,strict=True),1):
        witness=w[:112*(i+1)]
        previous=prefix
        prefix+=b
        old+=len(a)
        need(c.recover(prefix,witness,i)==j[:old],"acknowledged prefix")
        bad=prefix[:-1]+bytes([prefix[-1]^1])
        for blob,x in ((prefix[:-1],witness),(prefix,witness[:-1]),
                       (previous,witness[:-112]),(bad,witness)):
            rejected+=reject(lambda:c.recover(blob,x,i),"bad persisted prefix")
    rejected+=reject(lambda:c.recover(prefix+b"X",w,96),"unexpected trailer")
    rejected+=reject(lambda:c.recover(prefix[:48]+b"\2"+prefix[49:],w,96),"invalid mode")
    return prefix,rejected


def cold(binary,path,report,j,w):
    path.mkdir(exist_ok=False)
    for name,data in zip(local.NAMES,(j,w),strict=True):
        with (path/name).open("xb") as out:
            out.write(data)
    frames=list(c.chunks(j))
    records=[report["spec"]]
    for i,r in enumerate(report["rows"]):
        a=r["artifact"]
        admission=frames[i*3][4:-32]
        commit=frames[i*3+2][4:-32]
        records.append(dict(observation=c.observation(admission).decode(),
                            clock=unpack_from(">Q",commit,217)[0],
                            request=a["request"],artifact=r["sent"],slot=a["frame"]["slot"],
                            subject=r["subject"],cost=r["cost"]))
    reply=json.loads(subprocess.run([binary.resolve()],input=b"".join(c.wire(x)+b"\n" for x in records),
                                   cwd=path,stdout=subprocess.PIPE,check=True).stdout)
    need(reply==dict(cold_replayed=32,observations_rejected=32,matched_costs=160,
                     matched_subjects=32,model_calls=0,authority="DENY_ALL"),"Rust cold verification")
    need(all((path/k).read_bytes()==x for k,x in zip(local.NAMES,(j,w),strict=True)),
         "changed on Rust reopen")
    return reply


def exercise(report,session,binary,work):
    j,w=[(session/k).read_bytes() for k in local.NAMES]
    prior=local.inspect(report,j,w)
    original=list(c.chunks(j))
    packed=list(map(c.encode_frame,original))
    need([x[0] for x in packed]==[1,0,0]*32,"unexpected fallback")
    comparison,costs=comparisons(original,packed)
    prefix,rejected=prefix_tests(original,packed,j,w)
    work.mkdir(exist_ok=False)
    # Persist the coded version in the isolated working directory. Reload from the new files.
    for name,blob in [("candidate.dat",prefix),("unchanged.witness",w)]:
        with (work/name).open("xb") as out:
            out.write(blob)
    stored=(work/"candidate.dat").read_bytes()
    witness=(work/"unchanged.witness").read_bytes()
    decoded=c.recover(stored,witness,96)
    need(witness==w and decoded==j and sum(costs)==len(stored)+len(witness),"file identity")
    need(local.inspect(report,decoded,witness)==prior,"reparsed receipts")
    rust=cold(binary,work/"restored",report,decoded,witness)
    return dict(mode=report["mode"],report=v.digest(report),journals=report["journals"],
                coded_sha256=v.checksum(work/"candidate.dat"),coded_bytes=len(stored),
                witness_bytes=len(w),counts=costs,comparisons=comparison,
                prefix_checks=97,rejections=rejected,decoded=v.checksum(work/"restored"/local.NAMES[0]),
                cold=rust)


def pins():
    return {k:v.checksum(HERE/k) for k in FILES}


def summary(report,mode):
    ref=local.load(mode)[0]
    v.verify(ref)
    need(report["mode"]==mode and report["journals"]==ref["journals"]
         and report["report"]==v.digest(ref) and report["decoded"]==ref["journals"][local.NAMES[0]]
         and v.ishash(report["coded_sha256"]),"reports")
    orig=[5710+3*(i>=10)+336+152*(i==0) for i in range(32)]
    target=[n-c.SAVING+3+8*(i==0) for i,n in enumerate(orig)]
    need(report["counts"]==target and max(target)<=4*608
         and report["comparisons"]["schema"]==size_summary(target)
         and report["comparisons"]["raw"]==size_summary(orig)
         and report["coded_bytes"]+report["witness_bytes"]==sum(target)
         and report["witness_bytes"]==10864
         and report["prefix_checks"]==97 and report["rejections"]==386,"bounds")
    need(report["cold"]==dict(cold_replayed=32,observations_rejected=32,matched_costs=160,
                             matched_subjects=32,model_calls=0,authority="DENY_ALL"),"readback")
    return report["comparisons"]["schema"]


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--run",nargs=6,metavar=("BINARY","REPORT_A","SESSION_A",
                                             "REPORT_B","SESSION_B","NEW_WORK"))
    args=parser.parse_args()
    if args.run:
        binary,a,sa,b,sb,work=map(Path,args.run)
        work.mkdir(exist_ok=False)
        output=dict(phase="offline-representation-v4",code=pins(),binary=v.checksum(binary),
                    runtime_changed=False,admission=False,device_actions=0,rows=[])
        for src,session,mode in zip((a,b),(sa,sb),local.MODES,strict=True):
            d=json.loads(src.read_bytes())
            need(d["mode"]==mode,"input order")
            output["rows"].append(exercise(d,session,binary,work/mode))
        print(json.dumps(output,indent=2,sort_keys=True))
    else:
        d=json.loads((HERE/"plastic_v4_results.json").read_bytes())
        need(d["code"]==pins() and v.ishash(d["binary"]) and not d["runtime_changed"]
             and not d["admission"] and d["device_actions"]==0,"scope")
        for rep,mode in zip(d["rows"],local.MODES,strict=True):
            print(mode,summary(rep,mode))
