"""Reconcile completed driver receipts without holding upstream code, Rust, or the private overlay."""
from pathlib import Path
import hashlib,json,re,runpy,sys
P=Path(__file__).resolve().parent
d=runpy.run_path(str(P/"driver.py"))
sha,require,plan,tests=(d[k] for k in ("sha","require","plan","tests"))
def calculate(files):
    summaries=[]
    inputs=set()
    for path in files:
        r=json.loads(path.read_bytes())
        mode=r["mode"]
        mods=d["MODES"][mode]
        selected=tests(mods[-1:]) if mods else d["BASE"]
        count=plan["tests"]+len(tests(mods))
        check=r["preflight"]
        require(r["complete"] and check["ready"] and r["sandbox"]["rc"]==0,"completed run")
        require(check["lock"]==r["lock_after"]==d["scope"]["LOCK"],"lock identity")
        require(check["old_image"]==d["scope"]["IMAGE"] and not check["missing"] and check["rebuild_infer_from_source"],"fingerprint match")
        require(check["sources"]==plan["before"] and r["after"]==plan["after"],"sources")
        require(sha((P/"driver.py").read_bytes())==r["driver"] and sha(d["PRE"])==r["pre"] and sha(d["PLAN"])==r["plan"],"launcher hashes")
        require(r["jobs"]==1 and r["nice"]>=15 and r["load"]<1.15*r["cpu"] and r["available_kib"]>16*1024**2 and r["tmp_free"]>=1024**3,"limits")
        require(r["version"]=="rustc 1.96.0 (ac68faa20 2026-05-25)","rustc")
        require(sorted(r["extra"])==sorted(mods),"extensions")
        if not mods:require(r["compiled_source"]==plan["after"][d["B"]],"stock package")
        else:
            require(r["compiled_source"]!=plan["after"][d["B"]],"extension package")
            for k,h in r["extra"].items():
                require(re.fullmatch("[0-9a-f]{64}",h) and (k==d["PACKED"] or h==d["EXT"][k][0]),"extension pin")
        for name in [d["A"],d["B"],"listing","ignored","test"]:
            row=r[name]
            require(row["rc"]==0 and row["elapsed_ns"]>0,"successful step")
        require(r[d["A"]]["inputs"]==14 and r[d["B"]]["inputs"]==96+plan["added"]+len(mods),"rustc dep-info counts")
        inputs.add((r[d["A"]]["inputs_sha"],json.dumps(check["artifacts"],sort_keys=True)))
        require(r["listing"]["count"]==count and r["listing"]["baseline"]==plan["listing"],"complete list")
        require(r["ignored"]["stdout_bytes"]==0 and r["ignored"]["stdout_sha"]==sha(b""),"ignored list")
        raw=r["test"]["stdout"].encode()
        require(r["selected"]==selected and sha(raw)==r["test"]["stdout_sha"] and len(raw)==r["test"]["stdout_bytes"],"selected transcript")
        require(d["passed"](raw,selected,count-len(selected))==r["test"]["passed"],"outcomes")
        summaries.append(dict(mode=mode,tree=r["compiled_source"],modules=r["extra"],listed=count,
                              exercised=len(selected),passed=len(selected),filtered=count-len(selected),
                              inputs=[r[name]["inputs"] for name in (d["A"],d["B"])],
                              executable=r[d["B"]]["image"],receipt=sha(path.read_bytes())))
    require(len(inputs)==1,"shared core and direct dependency inputs")
    return dict(source=plan["commit"],typed_hash=plan["typed_hash"],libtest_keys=plan["listing"],runs=summaries)
if __name__=="__main__":
    files=[Path(x) for x in sys.argv[1:]] or sorted((P/"receipts").glob("*.json"))
    if not files:raise SystemExit("pass one or more completed JSON receipts")
    print(json.dumps(calculate(files),indent=2,sort_keys=True))
