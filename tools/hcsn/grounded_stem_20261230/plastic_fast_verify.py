"""Verify small ledger relations using the standard library. No physical attestation."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack

HERE = Path(__file__).resolve().parent
SOURCE = HERE if (HERE/"plastic_results.json").is_file() else HERE/"tools/hcsn/grounded_stem_20261230"
if __package__:
    from . import verify_plastic as old
elif SOURCE == HERE:
    import verify_plastic as old
else:
    from tools.hcsn.grounded_stem_20261230 import verify_plastic as old

FORMAT = "hepta.plastic.block.v1"
PREFIX = FORMAT.encode()+b"\x00"
STATIC = "44fa9d0b5a5d47412199f96040f17fc849e2de1980b0b30bad12591794c3e332"
POSITIONS = [13720604+4096*i for i in range(8)]


def need(ok,why):
    if not ok:
        raise ValueError(why)


def block_root(table):
    # Independent reconstruction via struct.pack; uses no NumPy or controller.
    parts = []
    for i,offset in enumerate(POSITIONS):
        payload = pack("<4f",*(row[i] for row in table))
        parts.append(sha256(PREFIX+b"policy"+pack(">QQ",offset,16)+payload).digest())
    return sha256(PREFIX+b"snapshot"+bytes.fromhex(STATIC)+b"".join(parts)).hexdigest()


def table_hash(table):
    return sha256(b"".join(pack("<8f",*row) for row in table)).hexdigest()


def verify(report=None):
    if report is None:
        report = json.loads((HERE/"plastic_fast_results.json").read_bytes())
    plastic = json.loads((SOURCE/"plastic_results.json").read_bytes())
    archive = old.verify(plastic)
    order = json.loads((SOURCE/"order_results.json").read_bytes())
    need(sha256((SOURCE/"PLASTIC_RESULTS.sha256").read_bytes()).hexdigest()==
         "b83f86d20031b143e916106364eb7241396ad926557aa748dc906d14f8c97512","archive")
    for row in (SOURCE/"PLASTIC_RESULTS.sha256").read_text().splitlines():
        expected,name = row.split()
        need(sha256((SOURCE/name).read_bytes()).hexdigest()==expected,"prior "+name)
    need(report["restart_matched"] is True and report["native_rerun"] is False and
         report["independent_observer"] is False and report["admission"] is False and
         report["device_actions"]==0,"scope")
    a,b = report["fast"],report["cold_full"]
    ledger = a["ledger"]
    need(a["ledger_sha256"]==b["ledger_sha256"]==old.digest(ledger),"cold ledger")
    need(a["source"]==b["source"] and a["source"]["code"]==[
        sha256((HERE/name).read_bytes()).hexdigest() for name in ("plastic_fast.py","plastic_fast_eval.py")],
        "runtime code")
    need(ledger["schema"]==FORMAT and ledger["static"]==STATIC and ledger["positions"]==POSITIONS
         and ledger["nbytes"]==403296368 and len(ledger["rows"])==32,"layout or size")
    need(len(b["flat_checks"])==32 and not a["flat_checks"],"separate flat audit")
    need(a["mode"]=="fast" and b["mode"]=="cold_full","mode")
    table = [[0]*8 for _ in range(4)]
    need(block_root(table)==ledger["base"],"base")
    for i,task in enumerate(order["rows"][:46]):
        costs = [row[0] for row in task["replay"][:8]]
        lo = min(costs)
        new = [[v+(1+3*int(k==task["context"]))*(cost-lo)
                for v,cost in zip(row,costs)] for k,row in enumerate(table)]
        if i==13:
            need(ledger["warm_table"]==new and ledger["warm"]==block_root(new),"warm")
        if i>=14:
            y = ledger["rows"][i-14]
            reference = plastic["rows"][i-14]
            need(y["case"]==i and y["table"]==new and y["slot"]==reference["choice"],"edit")
            need(y["table_sha256"]==table_hash(new)==task["physical"]["table_sha256"],"physical table")
            need(y["changed"]==task["physical"]["changed"] and 0<=y["max_error"]<.25,"readout")
            need(y["before"]==y["restored"]==block_root(table),"before or restored")
            need(y["after"]==y["replayed"]==block_root(new),"after or replayed")
            need(b["flat_checks"][i-14]==[reference["before"],reference["after"]]*2,"flat check")
        table = new
    required = {"immutable_parent_data","immutable_output_row","immutable_mapping",
                "bad_parent_id","wrong_shape","outside_range","substituted_parent_tensor",
                "unapproved_inside_change"} | {"outside_region_"+str(i) for i in range(9)}
    out = {}
    for run in (a,b):
        need(len(run["negatives"])==17 and set(run["negatives"])==required,"negative controls")
        need(run["archive"]==archive and run["effects"]==dict(gains=archive["saved"],
             logical_bytes=archive["write_bytes"],metrics=160),"prior effects")
        rows = run["per_round"]
        need(len(rows)==32 and all(v["all_us"]>=v["model_us"]>0 and v["all_forward_us"]>0
                   and (v["all_flat_us"]>0)==(run is b) for v in rows),"phase clocks")
        for key,quant in run["nearest_rank"].items():
            values = sorted(x[key] for x in rows)
            need(quant==dict(p50=values[15],p95=values[30],p99=values[31]),"nearest rank")
        t = run["nearest_rank"]["model_us"]
        need(run["python_only_comparison"]==dict(p95_le_1000000=t["p95"]<=1000000,
             p99_le_5000000=t["p99"]<=5000000),"threshold")
        out[run["mode"]] = t
    return dict(checked=32,flat_claims=128,metrics=160,ledger=a["ledger_sha256"],
                python_only=out,native_rerun=False)


def verify_untraced(data=None):
    source = (HERE/"plastic_fast_results.json").read_bytes()
    ledger = json.loads(source)["fast"]
    if data is None:
        data = json.loads((HERE/"plastic_fast_untraced_results.json").read_bytes())
    need(data["source_sha256"]==sha256(source).hexdigest() and
         data["script_sha256"]==sha256((HERE/"plastic_fast_untraced.py").read_bytes()).hexdigest(),
         "untraced source")
    need(data["native_rerun"] is False and data["tracemalloc"] is False and
         data["ledger"]==ledger["ledger_sha256"] and len(data["passes"])==2,"untraced scope")
    out = []
    for i,run in enumerate(data["passes"]):
        need(run["index"]==i and run["rows_sha256"]==old.digest(ledger["ledger"]["rows"]),
             "untraced physical records")
        rows = run["per_round"]
        need(len(rows)==32 and all(row["all_us"]>=row["model_us"]>0 and
             row["all_forward_us"]>0 and row["trial_cpu_us"]>0 and row["all_flat_us"]==0
             and "transient_bytes" not in row for row in rows),"untraced timing")
        for key,quant in run["nearest_rank"].items():
            values = sorted(x[key] for x in rows)
            need(quant==dict(p50=values[15],p95=values[30],p99=values[31]),"untraced nearest rank")
        t = run["nearest_rank"]["model_us"]
        need(run["p95_le_1000000"]==(t["p95"]<=1000000) and
             run["p99_le_5000000"]==(t["p99"]<=5000000),"untraced thresholds")
        out.append(t)
    return out


if __name__=="__main__":
    print(json.dumps(dict(main=verify(),untraced=verify_untraced()),sort_keys=True))
