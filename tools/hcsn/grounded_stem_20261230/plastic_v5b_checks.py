"""V5b deterministic arithmetic checks and isolated layout controls."""
from copy import deepcopy
import json
from pathlib import Path
from struct import pack
if __package__:
    from . import plastic_v5b_eval as ev
else:
    import plastic_v5b_eval as ev

pg,e,need=ev.pg,ev.e,ev.need
HERE=Path(__file__).resolve().parent


def check(summary):
    v4=json.loads((e.HERE/"plastic_v4_results.json").read_bytes())
    need(summary["schema"]=="hepta.local.v5.pages" and summary["code"]==ev.pins()
         and summary["reader"]==v4["binary"] and not any(summary[k] for k in
         ("power_cut","online_per_step","admission","device_actions")),"scope")
    expected={(m,b) for m in e.local.MODES for b in (1,2)}
    for record in summary["rows"]:
        key=record["mode"],record["group"]
        mode,group=key
        need(key in expected,"duplicate")
        expected.remove(key)
        v=next(f for f in v4["rows"] if f["mode"]==mode)
        e.summary(v,mode)
        need(record["input"]==v["report"] and record["original"]==v["journals"]
             and record["cold"]==v["cold"] and record["frame_count"]==96,"readback")
        sizes=v["counts"]
        expected_pad=[4096-80-sum(sizes[i:i+group])+159*group-6*group
                      for i in range(0,32,group)]
        need(expected_pad==record["padding"] and min(expected_pad)>=28,"page")
        n=32//group
        m=record["metrics"]
        io=record["process_io"]
        need(m["writes"]==m["file_syncs"]==io["syscw"]==n and
             m["bytes"]==io["wchar"]==io["write_bytes"]==record["logical_bytes"]==4096*n
             and record["device_bytes"] is None and record["allocated_bytes"]%512==0,"counts")
        need(record["headers"]["file_syncs"]==1 and record["headers"]["dir_syncs"]==2,"creation")
        fault=record["failures"]
        need(fault["stops"]==4*n and fault["old_prefixes"]==3*n and fault["acknowledged"]==n
             and fault["lost_or_reordered"]==3 and e.v.ishash(fault["sha256"]),"cuts")
        t=record["encode_write_sync_ns"]
        need(0<t["p50"]<=t["p95"]<=t["maximum"]<=t["total"],"clock")
    need(not expected,"missing")
    return dict(stops=384,confirmed=96,pre_ack=288,independent_device_bytes=None)


def controls():
    for slot in range(9):
        for i,n in [(2,932),(95,933)]:
            # Synthetic byte layout only. It never becomes evidence or a submitted record.
            frame=pack(">I",n)+bytes(225)+pg.pulse(slot)+bytes(n-385+32)
            encoded=pg.encode_record(frame,i)
            need(len(encoded)==len(frame)-158 and pg.decode_record(encoded)==frame,"bijection")
            wrong=frame[:333]+bytes([frame[333]^1])+frame[334:]
            ev.trial.reject(lambda:pg.encode_record(wrong,i))
    ev.trial.reject(lambda:pg.recover(b"",(0,pg.ZERO),3))
    need(2227+2067-2*159+12+80==4068<=4096 and 2227+2067+12+80>4096,
         "boundary")
    need(4096>4*608 and 4096<2*4*608,"batch effect")


if __name__=="__main__":
    d=json.loads((HERE/"plastic_v5b_results.json").read_bytes())
    print(check(d))
    controls()
    for path in [("power_cut",),("rows",0,"padding",0),("rows",1,"device_bytes"),
                 ("rows",2,"metrics","file_syncs"),("rows",3,"failures","stops")]:
        forged=deepcopy(d)
        row=forged
        for k in path[:-1]:
            row=row[k]
        row[path[-1]]=1
        ev.trial.reject(lambda:check(forged))
    print("18 synthetic round trips, 19 unsupported layouts, 5 rejected alterations")
