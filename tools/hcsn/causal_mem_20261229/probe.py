"""Offline CPU rehearsal. No host journal, GPU, credentials, network or effect path."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import argparse
import ctypes as ct
import itertools
import json
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
from time import perf_counter_ns

sys.dont_write_bytecode = True
from memory import FORMAT, SLOTS, Owner, decode, wire
from slot import Kernel, Q, ZERO, require, sha

HERE = Path(__file__).resolve().parent
STEM = HERE.with_name("causal_stem_20261229")
PIN = "29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2"
SIZES = ("compact","0.1B","0.5B","1B")
SOURCES = "ABCADE"
CUT = 7


def catalog_for(size, tmp):
    raw = (STEM / "RELEASE.json").read_bytes()
    require(sha(raw) == PIN, "release pin")
    ledger = json.loads(raw)["files"]
    prefix = f"results/{size}/"
    reads = ["stem.py","protected.py","program.py","infer.py","shadow.py","native.py",
             "q24_renewal.hepta"] + [prefix+n for n in
                                   ("weights.npz","ci_prior.npz","transfer.json","build.json")]
    for name in reads:
        raw = (STEM / name).read_bytes()
        require([len(raw),sha(raw)] == ledger[name], "sealed input " + name)
    sys.path.insert(0,str(STEM))
    import numpy as np
    from infer import verified_model
    from native import Native
    from shadow import Readout, events
    from stem import HEADS, digest
    require(HEADS[1:3] == SLOTS, "head order")
    start = perf_counter_ns()
    base, edit = verified_model(size), verified_model(size,"ci")
    x = np.concatenate([events(),events()[:,:2]],axis=1)
    native, head = Native(tmp), Readout(tmp)
    keys, state = base.run(x,native=native)
    y, z = head(keys[0],base.head), head(keys[0],edit.head)
    changed = np.argwhere(y != z).tolist()
    require(changed == [[i,2,0] for i in range(len(SOURCES))], "unexpected edit footprint")
    frames = []
    for i, source in enumerate(SOURCES):
        row = y[i] if i < 2 else z[i]
        frames.append(dict(source=source, index=i+1, generation=1 if i < 2 else 2,
                           event_sha256=digest(x[0,i]), MEM=row[1].tolist(), PRED=row[2].tolist()))
    catalog = dict(schema=FORMAT, release=PIN, preset=size, authority="DENY_ALL", frames=frames,
                   heads=[digest(m.head) for m in (base,edit)], weights=[
                       ledger[prefix + n][1] for n in ("weights.npz","ci_prior.npz")])
    info = dict(catalog=catalog, catalog_sha256=sha(wire(catalog)), checked_inputs=len(reads),
                numpy=np.__version__, recurrence=native.report, head=head.report,
                hidden_sha256=digest(state), changed_q24_scores=changed,
                before_edit_pred0=y[:,2,0].tolist(), after_edit_pred0=z[:,2,0].tolist(),
                load_build_and_forward_ns=perf_counter_ns()-start)
    return catalog, info


def scenario():
    """Explicit golden snapshots. No use of Owner or its reducer."""
    # op, argument, MEM sources by frame ID, PRED sources by ID, high-water, revoked
    def m(i):
        return {"slot":"MEM","index":i}
    def p(i):
        return {"slot":"PRED","index":i}
    return [
        ("HOLD","PRED", [],[],[0,0],[]),
        ("WRITE",m(1),[1],[],[1,0],[]),
        ("WRITE",p(1),[1],[1],[1,1],[]),
        ("HOLD","MEM",[1],[1],[1,1],[]),
        ("WRITE",m(2),[1,2],[1],[2,1],[]),
        ("WRITE",p(2),[1,2],[1,2],[2,2],[]),
        ("UPGRADE",None,[1,2],[1,2],[2,2],[]),
        ("WRITE",m(3),[1,2,3],[1,2],[3,2],[]),
        ("WRITE",p(3),[1,2,3],[1,2,3],[3,3],[]),
        ("ROLLBACK",7,[1,2],[1,2],[3,3],[]),
        ("REVOKE","A",[2],[2],[3,3],["A"]),
        ("ROLLBACK",9,[2,3],[2,3],[3,3],["A"]),
        ("HOLD","PRED",[2,3],[2,3],[3,3],["A"]),
        ("RESET",None,[],[],[3,3],["A"]),
        ("WRITE",m(5),[5],[],[5,3],["A"]),
        ("WRITE",p(5),[5],[5],[5,5],["A"]),
        ("WRITE",m(6),[5,6],[5],[6,5],["A"]),
        ("WRITE",p(6),[5,6],[5,6],[6,6],["A"]),
        ("REVOKE","E",[5],[5],[6,6],["A","E"]),
        ("ROLLBACK",18,[5],[5],[6,6],["A","E"]),
        ("REVOKE","D",[],[],[6,6],["A","E","D"]),
        ("ROLLBACK",17,[],[],[6,6],["A","E","D"]),
        ("HOLD","MEM",[],[],[6,6],["A","E","D"]),
    ]


def golden(catalog):
    root = tip = sha(wire(catalog))
    rows = []
    for seq, (op,arg,mem,pred,high,blocked) in enumerate(scenario(),1):
        q = dict(op=op, argument=arg, seq=seq, op_id=f"op-{seq}", root=root, parent=tip,
                 epoch=1+int(seq>14), generation=1+int(seq>7))
        ids = dict(MEM=mem,PRED=pred)
        values = {}
        for slot, keep in ids.items():
            values[slot] = None if not keep else [
                catalog["frames"][i-1][slot] for i in (min(keep), max(keep))]
        state = dict(ids=ids, values=values, high=dict(zip(SLOTS,high,strict=True)),
                     blocked=blocked,epoch=1+int(seq>=14),generation=1+int(seq>=7))
        raw = wire(dict(request=q,state=state))
        tip = sha(raw)
        rows.append((q,state,tip,raw))
    return rows


def reject(fn, reason, kind=ValueError):
    try:
        fn()
    except kind as e:
        require(reason is None or str(e) == reason, f"wrong rejection {e!r}")
        return
    raise AssertionError("invalid input accepted " + str(reason))


def negative(owner, rows, seq, cases):
    before = owner.tip, owner.kernel.calls, wire(owner.state)
    def test(label, reason, op="HOLD",arg="MEM", **bad):
        q = owner.request("fresh",op,arg)
        q.update(bad)
        reject(lambda:owner.apply(q),reason)
        cases.append(label)
    if seq == 0:
        test("early switch","cutover","UPGRADE",None)
        test("early edited frame","origin generation","WRITE",dict(index=3,slot="MEM"))
        test("unexpected field","version or schema",authority="ALLOW")
        test("boolean clock","version or schema",seq=True)
        test("missing slot","hold type","HOLD",None)
        test("non-memory head","write type","WRITE",dict(index=1,slot="ACT"))
        test("boolean index","write type","WRITE",dict(index=True,slot="MEM"))
        test("supplied payload","write type","WRITE",dict(index=1,slot="MEM",value=[1]*4))
        test("unknown opcode","operation","PROMOTE",None)
        test("unknown source","revocation","REVOKE","Z")
        test("reset payload","reset","RESET","MEM")
    if seq == CUT:
        test("wrong catalog","version or schema",root="0"*64)
        test("old parent","version or schema",parent=rows[1][2])
        test("old generation","version or schema",generation=1)
        test("old seq","version or schema",seq=2)
        test("switch again","cutover","UPGRADE",None)
        test("pre-upgrade target","barrier","ROLLBACK",6)
        test("bad target type","target revision","ROLLBACK",True)
        test("future target","target revision","ROLLBACK",8)
        test("conflicting id","conflicting retry",op_id="op-2")
    if seq == 10:
        test("write after rollback","event time","WRITE",dict(index=3,slot="PRED"))
    if seq == 11:
        test("revoked origin","revoked source","WRITE",dict(index=4,slot="PRED"))
        test("repeat tombstone","revocation","REVOKE","A")
    if seq == 14:
        test("pre-reset target","barrier","ROLLBACK",13)
        test("old epoch","version or schema",epoch=1)
        test("tombstone after reset","revoked source","WRITE",dict(index=4,slot="MEM"))
    if seq == 15:
        test("cross-slot late event","event time","WRITE",dict(index=4,slot="PRED"))
    require(before == (owner.tip,owner.kernel.calls,wire(owner.state)), "rejection mutated state")


def check_prediction(owner, seq):
    # Explicit allow-list on the fixed trace. A partial pair, old generation or
    # restored older value must never become an implicit next-event input.
    valid = {3:1,4:1,6:2,9:3,12:3,13:3,16:5,18:6}
    result = owner.previous_prediction()
    if seq not in valid:
        require(result is None, "prediction on incomparable slots")
        return None
    i = valid[seq]
    frame = owner.frames[i-1]
    expected = dict(authority="DENY_ALL",event=i+1,previous=i,receipt=owner.tip,
                    generation=1+int(seq>=7),epoch=1+int(seq>=14),
                    prediction=[p+p-(1<<24) for p in frame["PRED"]]+frame["MEM"])
    require(wire(result) == wire(expected), "typed prediction")
    return result


def child(directory, root, phase):
    catalog = decode((directory/"catalog.json").read_bytes())
    require(sha(wire(catalog)) == root, "input pin")
    rows = golden(catalog)
    start, end = {"prefix":(0,CUT),"resume":(CUT,len(rows)),"cold":(len(rows),len(rows))}[phase]
    tip = root if start == 0 else rows[start-1][2]
    build = directory / phase
    build.mkdir()
    kernel = None if phase == "cold" else Kernel(build)
    begin = perf_counter_ns()
    with Owner(directory/"records",catalog,root,tip,kernel) as owner:
        replay_ns = perf_counter_ns()-begin
        if start:
            require(wire(owner.state) == wire(rows[start-1][1]), "cold state")
            require(kernel is None or not kernel.calls, "cold dispatch")
        reject(lambda: Owner(directory/"records",catalog,root,tip),None,BlockingIOError)
        # An unrelated process opens the same lock inode and must be refused.
        contender = subprocess.run([sys.executable,"-B","-c",
            "import sys,fcntl\n"
            "f=open(sys.argv[1], 'a+b')\n"
            "try: fcntl.flock(f, fcntl.LOCK_EX|fcntl.LOCK_NB)\n"
            "except BlockingIOError: sys.exit(37)",
            str(directory/"records"/"local.lock")],timeout=20)
        require(contender.returncode == 37, "cross-process lock failure")
        check_prediction(owner,start)
        predictions = {}
        rejected = []
        retries = 0
        counts = []
        begin = perf_counter_ns()
        for i in range(start,end):
            negative(owner,rows,i,rejected)
            if i in (CUT,11,14):
                q,_,receipt,_ = rows[1]
                before = owner.tip, kernel.calls
                require(owner.apply(q) == {"duplicate":True,"receipt":receipt} and
                        (owner.tip,kernel.calls) == before, "non-idempotent")
                retries += 1
            q, state, receipt, expected = rows[i]
            prior = kernel.calls
            reply = owner.apply(q)
            require(reply == dict(duplicate=False,receipt=receipt) and
                    wire(owner.state) == wire(state) and
                    (directory/"records"/f"{i+1:020}.json").read_bytes() == expected,
                    "unexpected commit")
            counts.append(kernel.calls-prior)
            predictions[str(i+1)] = check_prediction(owner, i+1)
        apply_ns = perf_counter_ns()-begin
        if phase == "cold":
            reject(lambda: owner.apply(owner.request("new","HOLD","MEM")),"read-only")
        report = dict(phase=phase, cold_verified_revisions=start, newly_committed=end-start,
                      rejected_before_dispatch=rejected, idempotent_retries=retries,
                      same_process_contention_rejected=True, cross_process_contention_rejected=True,
                      predictions=predictions, replay_ns=replay_ns,
                      commit_and_check_ns=apply_ns, tip=owner.tip, hia_calls_per_commit=counts,
                      hia_calls=sum(counts), hia_ffi_ns=kernel.ffi_ns if kernel else 0,
                      kernel=kernel.info if kernel else None)
        require(kernel is None or kernel.calls == sum(counts), "dispatch count")
        if phase == "prefix":
            # Test instrumentation only. Deliberately omit a normal process return.
            (directory/"prefix-metrics.json").write_bytes(wire(report))
            os._exit(73)
        print(wire(report).decode())


def damage(directory, catalog, rows):
    root = sha(wire(catalog))
    tip = rows[-1][2]
    records = directory/"records"
    reject(lambda:Owner(records,catalog,root,rows[-2][2]),"external tip mismatch")
    reject(lambda:Owner(records,dict(catalog,preset="other"),root,tip),"catalog pin")
    checks = ["wrong tip","changed catalog"]
    for label in ("missing interior","missing suffix","torn tail","value corruption",
                  "wrong generation","reordered","noncanonical"):
        path = directory/f"bad-{len(checks)}"
        shutil.copytree(records,path)
        files = sorted(path.glob("*.json"))
        if label == "missing interior":
            files[5].unlink()
            reason = "revision gap"
        elif label == "missing suffix":
            files[-1].unlink()
            reason = "external tip mismatch"
        elif label == "torn tail":
            files[-1].write_bytes(files[-1].read_bytes()[:-1])
            reason = None
        elif label == "reordered":
            files[7].write_bytes(files[8].read_bytes())
            reason = "version or schema"
        elif label == "noncanonical":
            files[-1].write_bytes(files[-1].read_bytes()+b"\n")
            reason = "noncanonical data"
        else:
            obj = decode(files[8].read_bytes())
            if label == "value corruption":
                obj["state"]["values"]["PRED"][1][0] += 1
                reason = "replay mismatch"
            else:
                obj["request"]["generation"] = 1
                reason = "version or schema"
            files[8].write_bytes(wire(obj))
        reject(lambda: Owner(path,catalog,root,tip),reason)
        checks.append(label)
    return checks


def run(size, temp):
    parent = Path(temp)/size
    (parent/"records").mkdir(parents=True)
    catalog, info = catalog_for(size, parent)
    root = info["catalog_sha256"]
    (parent/"catalog.json").write_bytes(wire(catalog))
    rows = golden(catalog)
    phases = []
    for phase in ("prefix","resume","cold"):
        rc = 73 if phase == "prefix" else 0
        begin = perf_counter_ns()
        proc = subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"--child",
                               str(parent),root,phase],stdout=subprocess.PIPE,timeout=90)
        require(proc.returncode == rc, f"subprocess failure {phase} {proc.returncode}")
        data = (parent/"prefix-metrics.json").read_bytes() if rc else proc.stdout.strip()
        report = decode(data)
        require(report["phase"] == phase and
                report["tip"] == rows[(CUT-1) if rc else -1][2], "child receipt")
        phases.append(dict(**report,exit_code=rc,subprocess_ns=perf_counter_ns()-begin))
    for seq, (_,_,_,raw) in enumerate(rows,1):
        require(raw == (parent/"records"/f"{seq:020}.json").read_bytes(),"external witness")
    calls = sum(p["hia_calls"] for p in phases)
    info.update(phases=phases,journal_bytes=sum(len(row[3]) for row in rows),
                catalog_bytes=len(wire(catalog)),checked_revisions=len(rows),
                slot_hia_calls=calls,slot_ffi_buffer_bytes=calls*256,
                corruption_rejections=damage(parent,catalog,rows),
                snapshots=[dict(seq=i+1,state=entry[1],receipt=entry[2])
                           for i,entry in enumerate(rows) if i+1 in (7,9,10,11,12,14,18,20,22)])
    return info


def exercise(tmp):
    k = Kernel(tmp)
    edge = -8*Q, -1, 0, 8*Q
    words = [ZERO,edge,(8*Q,1,-8*Q,-1)]
    actions = [("HOLD",None),("RESET",None)] + [("WRITE",v) for v in words]
    for seq in itertools.product(actions,repeat=5):
        current, log = None, []
        for op,v in seq:
            current = k.step(current,op,v)
            if op == "WRITE":
                log.append(v)
            elif op == "RESET":
                log.clear()
            require(current == ((log[0],log[-1]) if log else None), "finite enumeration")
    enumeration = k.calls
    tested = []
    for label,index,bad in (("tag",0,3),("bit",1,2),("first",2,-8*Q-1),
                            ("latest",3,8*Q+1),("value",4,-8*Q-1)):
        values = [1,1,0,0,0]*4
        values[-5+index] = bad
        reject(lambda:k.invoke(struct.pack("<20q",*values)),"native rejection")
        tested.append(label)
    src = ct.create_string_buffer(160)
    dst = ct.create_string_buffer(96)
    for label,a,b in (("short input",159,96),("short output",160,95)):
        require(k.func(src,a,dst,b) != 0,"bad size")
        tested.append(label)
    for value in ((True,0,0,0),(1,2),[1,2,3,4],(8*Q+1,0,0,0)):
        reject(lambda:k.step(None,"WRITE",value),"Q24 domain")
    reject(lambda:k.step(None,"HOLD",ZERO),"action payload")
    reject(lambda:k.step(None,"RESET",ZERO),"action payload")
    initial = current = k.step(k.step(None,"WRITE",edge),"WRITE",ZERO)
    n = 65536
    before = k.ffi_ns
    begin = perf_counter_ns()
    for _ in range(n):
        current = k.step(current,"HOLD")
        require(current == initial,"HOLD drift")
    return dict(kernel=k.info, exhaustive_sequences=len(actions)**5,
                exhaustive_calls=enumeration, malformed_native_rejections=tested,
                malformed_host_rejections=6, consecutive_holds=n, hold_initial=initial,
                hold_final=current, max_abs_drift_q24=0, hold_wall_ns=perf_counter_ns()-begin,
                hold_ffi_ns=k.ffi_ns-before, hold_ffi_buffer_bytes=n*256,
                calls_including_invalid=k.calls+2)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes",choices=SIZES,nargs="+",default=SIZES)
    ap.add_argument("--child",nargs=3,metavar=("TEMP","ROOT","PHASE"))
    args = ap.parse_args()
    if args.child:
        child(Path(args.child[0]),*args.child[1:])
    else:
        require(len(set(args.sizes)) == len(args.sizes),"duplicate preset")
        with tempfile.TemporaryDirectory() as tmp:
            result = dict(format=FORMAT,authority="DENY_ALL",host_effects=0,gpu_calls=0,
                          hardware=platform.machine(),python=platform.python_version(),
                          openblas_threads=os.environ["OPENBLAS_NUM_THREADS"],
                          files={n:sha((HERE/n).read_bytes()) for n in
                                 ("slot.hepta","slot.py","memory.py","probe.py")},
                          event_plan=scenario(),slot=exercise(tmp),
                          runs={size:run(size,tmp) for size in args.sizes})
            print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
