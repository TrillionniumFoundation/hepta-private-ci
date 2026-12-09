"""Independent raw-evidence reduction; no solver, runtime or client calls."""
import gzip
import hashlib
import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

folder = Path(sys.argv[1])
def take(name):
    raw = (folder / name).read_bytes()
    return json.loads(gzip.decompress(raw)), {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

opt,h1=take("joint-optimization.json.gz")
owned,h2=take("joint-owner.json.gz")
assert opt["ok"] and owned["ok"]
def verify(record, p, c):
    enc, masks, fallback, asks = (record[k] for k in ("encoding","masks","fallback","ask"))
    assert sum(masks) == 65535 and len(enc)==16
    for i, mask in enumerate(masks):
        assert mask and mask == sum(1<<x for x, message in enumerate(enc) if message==i)
    wrong, attempts, rejected, answered = F(), F(), F(), F()
    for word,m in enumerate(enc):
        posterior=[]
        for j in range(4):
            values=[(w>>j)&1 for w,code in enumerate(enc) if code==m]
            minority=min(values.count(0),values.count(1))
            posterior.append(F(minority,len(values)))
            assert fallback[m][j] == (sum(values)*2>len(values))
            assert asks[m][j] == (p*posterior[-1]>c)
            if asks[m][j]:
                attempts += F(1,64)
                rejected += F((word>>j&1)!=fallback[m][j],64)
            else:
                answered += F((word>>j&1)!=fallback[m][j],64)
    wrong=answered+(1-p)*rejected
    assert (wrong,attempts,wrong+c*attempts,answered+rejected)==tuple(
        F(record[k]) for k in ("error","attempts","loss","no_read"))
    return dict(attempts=str(attempts),wrong=str(wrong),loss=str(wrong+c*attempts),
                wrong_always_guess=str(answered+rejected))
grid={}
for row in opt["results"]:
    key=(row["p16"],row["c16"],row["bits"])
    assert key not in grid
    grid[key]=verify(row["policy"], F(key[0],16), F(key[1],16))
assert len(grid)==50
witness=verify(opt["independent"]["policy"],F(3,4),F(1,16))
main=grid[12,1,2]
assert all(main[k]==witness[k] for k in ("attempts","loss"))
p=F(3,4)
summed_risk=summed_ask=F()
live=owned["actual"]
groups=Counter()
seen=set()
for word,j,status,code,post,ask,answer,truth,found in live["rows"]:
    k=(word,j,status)
    assert k not in seen
    seen.add(k)
    weight=p if status=="allowed" else 1-p
    enc=opt["main"]["encoding"]
    assert code==enc[word] and truth==word>>j&1
    same=[x for x in range(16) if enc[x]==code]
    v=F(sum(x>>j&1 for x in same),len(same))
    assert F(post)==v and ask==(min(v,1-v)*p>F(1,16))
    assert found==(ask and status=="allowed")
    assert answer==(truth if found else int(v>F(1,2)))
    summed_risk+=weight*(truth!=answer)/64
    summed_ask+=weight*ask/64
    groups[status]+=1
assert len(seen)==128 and set(groups.values())=={64}
assert (summed_risk,summed_ask)==(F(main["wrong"]),F(main["attempts"]))
receipts=owned["committed_receipts"]
assert len({(r["partition_digest"],r["request_id"]) for r in receipts})==len(receipts)
assert all(r["status"]=="committed" and r["state_applied"] for r in receipts)
by_partition={}
for row in receipts:by_partition.setdefault(row["partition_digest"],[]).append(row["sequence"])
assert all(sorted(v)==list(range(1,len(v)+1)) for v in by_partition.values())
read=[r for r in receipts if r["request_id"].startswith("read-")]
checked=[r for r in receipts if r["request_id"].startswith("verify-")]
assert len(read)==2*len(checked)==128*summed_ask
assert sum(r["output"]["found"] for r in read)==len(checked)
assert sum(r["work_units"] for r in read)==owned["costs"]["read_units"]
assert sum(r["work_units"] for r in checked)==owned["costs"]["verify_units"]
asked_keys={(word,j) for word,j,n,_,_,ask,*_ in live["rows"] if ask}
for word,j in sorted(asked_keys):
    pair=[r for r in read if r["request_id"]==f"read-{word}-{j}"]
    assert len(pair)==2 and len({r["partition_digest"] for r in pair})==2
    assert {tuple(sorted(r["output"].items())) for r in pair}=={
        tuple(sorted({"found":True,"value":(word>>j)&1}.items())),
        tuple(sorted({"found":False,"value":None}.items()))}
    assert len([r for r in checked if r["request_id"]==f"verify-{word}-{j}"])==1
assert min(asked_keys)[0]<8
assert all(r["output"]["passed"] for r in checked)
assert live["cold_same_request_identical"] and live["sqlite_quick_check"]=="ok"
print(json.dumps(dict(passed=True,raw_assets=[h1,h2],exact_grid_count=len(grid),
    independently_checked_main=main,meet_in_middle=witness,
    old=verify(opt["parent_fixed_policy"],p,F(1,16)),owner_rows=len(seen),
    read_calls=len(read),verifier_calls=len(checked),physical_commit_count=len(receipts),
    read_work_units=owned["costs"]["read_units"],rule_work_units=owned["costs"]["verify_units"],
    neural_forwards=0,solver_reruns=0,owner_reruns=0),sort_keys=True,indent=2))
