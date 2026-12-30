"""Cut a new forked appender at all ten boundaries of each of the 96 frames."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic_ns
if __package__:
    from . import plastic_v5_store as s
else:
    import plastic_v5_store as s

h,e,c=s.h,s.h.e,s.h.c
need=s.need
HERE=Path(__file__).resolve().parent


def inputs(report,source):
    journal,witness=[(source/n).read_bytes() for n in e.local.NAMES]
    e.local.inspect(report,journal,witness)
    raw=list(c.chunks(journal))
    need(len(raw)==96 and [c.encode_frame(x)[0] for x in raw]==[1,0,0]*32,"out of measured domain")
    return journal,witness,raw


def source_pins():
    return {x:e.v.checksum(HERE/x) for x in ("plastic_v5_store.py","plastic_v5_crashes.py")}


def expected_append(group,stop):
    return tuple(len(x) if j<stop//3 or (j==stop//3 and stop%3)
                 else len(x)//2 if j==stop//3 else 0 for j,x in enumerate(group))


def reject(fn):
    return e.reject(fn,"invalid persistence state")


def counterexamples(files,anchor,previous):
    j,w,t=files
    stale=tuple(x[:n] for x,n in zip(files,s.lengths(previous),strict=True))
    # A valid whole-prefix rollback is undetectable from local state alone.
    need(s.local_tail(stale)==previous and s.recover(stale,previous)[2]==(0,0,0),"older prefix")
    refused=reject(lambda:s.recover(stale,anchor,False))
    for bad in [(j[:-1],w,t),(j,w[:-1],t),(j,w,t[:-1]),
                (j[:60]+bytes([j[60]^1])+j[61:],w,t),
                (j,w[:115]+bytes([w[115]^1])+w[116:],t),
                (j,w,t[:76]+bytes([t[76]^1])+t[77:]),
                (j,w,t[:-40]+t[-80:-40])]:
        refused+=reject(lambda:s.recover(bad,anchor,False))
    return dict(stale_whole_set_locally_valid=True,invalid_with_current_tip=refused)


def exercise(report,source,folder,binary):
    start=monotonic_ns()
    journal,witness,raw=inputs(report,source)
    path=folder/"campaign"
    folder.mkdir(mode=0o700,exist_ok=False)
    headers=s.head(h.MAGIC+journal[:40],witness[:112])
    initial=s.measure()
    s.create(path,headers,initial)
    anchor=s.cursor(0,headers)
    need(s.recover(s.load(path),anchor)==(journal[:40],witness[:112],(0,0,0)),"headers")
    old=40
    counts={name:0 for name in s.STOPS}
    stage_bytes=[0]*10
    strict_rejections=0
    prefix_reads=0
    ahead=0
    repair_syncs=0
    restart_checks=0
    confirmed=0
    pressure=[]
    costs=[]
    acknowledgments=[]
    for i,original in enumerate(raw,1):
        encoded=h.encode(original)
        group=s.next_record(anchor,encoded,witness[112*i:112*(i+1)])
        new_anchor=s.cursor(i,group)
        previous=anchor
        pressure.append(sum(map(len,group)))
        for stop in range(10):
            reply=s.interrupt(path,group,stop)
            counts[s.STOPS[stop]]+=1
            files=s.load(path)
            delta=tuple(len(k)-a for k,a in zip(files,s.lengths(anchor),strict=True))
            need(delta==expected_append(group,stop),"cut point mismatch")
            stage_bytes[stop]+=sum(delta)
            if stop<9:
                need(not reply,"premature reply")
                strict_rejections+=reject(lambda:s.recover(files,anchor))
                j,w,dropped=s.recover(files,anchor,strict=False)
                need(dropped==delta and j==journal[:old] and w==witness[:112*i],"prefix recovery")
                prefix_reads+=1
                if stop in (7,8):
                    need(s.local_tail(files)==new_anchor and
                         s.recover(files,new_anchor)[:2]==(journal[:old+len(original)],witness[:112*(i+1)]),
                         "locally complete, unacknowledged")
                    ahead+=1
                repair_syncs+=s.repair_test_copy(path,anchor)
                need(s.recover(s.load(path),anchor)==(j,w,(0,0,0)),"repair")
                restart_checks+=1
            else:
                need(reply==new_anchor[1],"wrong acknowledgment")
                anchor=(i,reply)
                old+=len(original)
                need(s.recover(files,anchor)==(journal[:old],witness[:112*(i+1)],(0,0,0)),
                     "lost acknowledged frame")
                confirmed+=1
                acknowledgments.append(reply)
        if i%3==0:
            costs.append(sum(pressure[-3:])+int(i==3)*sum(map(len,headers)))
        if i%24==0:
            import sys
            print(report["mode"],i,"/96",file=sys.stderr,flush=True)
    files=s.load(path)
    need(sum(costs)==sum(map(len,files)) and max(costs)<=2432,"logical size")
    ctrl=counterexamples(files,anchor,previous)
    j,w,_=s.recover(files,anchor)
    need(j==journal and w==witness,"full identity")
    e.local.inspect(report,j,w)
    cold=e.cold(binary,folder/"rust_restored",report,j,w)
    return dict(mode=report["mode"],report=e.v.digest(report),journals=report["journals"],
                recovered=[sha256(x).hexdigest() for x in (j,w)],original_sizes=[len(j),len(w)],
                tip_set=sha256(b"".join(acknowledgments)).hexdigest(),
                files={name:dict(length=len(data),sha256=sha256(data).hexdigest())
                       for name,data in zip(s.NAMES,files,strict=True)},cold=cold,
                counts=counts,sigkill=sum(counts.values()),strict_rejections=strict_rejections,
                exact_recoveries=prefix_reads,local_ahead=ahead,repair_file_fsync=repair_syncs,
                restored_prefixes=restart_checks,acknowledged_then_killed=confirmed,
                stage_bytes=stage_bytes,logical=e.size_summary(costs),increments=costs,
                header_calls=initial,control=ctrl,wall_ns=monotonic_ns()-start)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("binary",type=Path)
    ap.add_argument("report_a",type=Path)
    ap.add_argument("session_a",type=Path)
    ap.add_argument("report_b",type=Path)
    ap.add_argument("session_b",type=Path)
    ap.add_argument("new_work",type=Path)
    a=ap.parse_args()
    a.new_work.mkdir(mode=0o700,exist_ok=False)
    out=dict(schema="hepta.local.v5.process-cuts",code=source_pins(),v4=e.pins(),
             hybrid=e.v.checksum(Path(h.__file__)),reader=e.v.checksum(a.binary),
             power_failure_tested=False,independent_external_anchor=False,
             live_service_changes=False,admission=False,device_actions=0,rows=[])
    for mode,report,source in zip(e.local.MODES,(a.report_a,a.report_b),(a.session_a,a.session_b),strict=True):
        data=json.loads(report.read_bytes())
        need(data["mode"]==mode,"input order")
        out["rows"].append(exercise(data,source,a.new_work/mode,a.binary))
    print(json.dumps(out,indent=2,sort_keys=True))
