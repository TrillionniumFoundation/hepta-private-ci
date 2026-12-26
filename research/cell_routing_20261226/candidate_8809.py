"""Recheck two independent incompatibilities in a pinned unmerged source snapshot."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tomllib

PR_HEAD = "f83159b4eebcf5ecf23a969fc4481e7ae3976226"
PIN = {
    "codex-rs/hepta-infer-core/src/durable_control.rs": "c6b6df50d2ec94b3414d600e9bfd8ea73da5d8bf54d4fa28318e1ee19e42a66b",
    "codex-rs/hepta-infer-core/src/durable_scaling_tests.rs": "cdd81dba98ba73b0143ec20f6f9c30b1f68601170770262651226835a3f71436",
    "codex-rs/hepta-infer-core/src/ordinary_liability.rs": "33e88ddfe57a3f56af5e19b83780812211ba3b195342b9b3b272bd9539f5bd7d",
    "codex-rs/Cargo.lock": "14498905c390f0ac9a254c839b924b677cf36ad9ec188acb43478bc61025db26",
    "codex-rs/hepta-matrixd/tests/fixtures/linux_synapse/CURRENT_SOURCE_POLICY.json": "c9186315e98658c46e0d3de30a31a7392bbc0e9badce028f47b9ede86be8e646",
    "scripts/hepta_synapse_source_candidate.py": "dce45bbbbbf2d6cb26ba3f0d87ebd44150ebbde544c9a1142b5cdeea2bd833af",
    "codex-rs/hepta-infer-core/src/native_liability.rs": "910b4e8fb103e0968f288bc0b6bbd6f029963a7c4817207f727f5b25c5dc6af6"
}


def check(condition):
    if not condition:
        raise ValueError("snapshot or assumption mismatch")


def wal(n):
    # Exact Submit payload for the fixture, including one newline per event.
    line = "submit|scope-{}|baseline-principal|"+"1"*64+"|"+"2"*64+"|16|100000|"+"3"*64+"\n"
    return sum(len(line.format(i).encode()) for i in range(n))


def accounting():
    budget,hold = 64*1024*1024,16*1024
    def cost(n):
        return wal(n)+hold*n
    low,high = 0,4096
    while high-low>1:
        mid = (high+low)//2
        if cost(mid)<=budget:
            low = mid
        else:
            high = mid
    check(cost(low)<=budget<cost(high))
    check([wal(n) for n in (64,256,1024)]==[15350,61586,246698])
    return dict(limit=budget,hold=hold,
                rows=[[n,wal(n),cost(n),budget-cost(n)] for n in (64,256,1024,low,high,4096)])


def run(root):
    docs = {}
    for p,expected in PIN.items():
        raw = (root/p).read_bytes()
        check(sha256(raw).hexdigest()==expected)
        docs[Path(p).name] = raw.decode()
    contracts = json.loads(docs["CURRENT_SOURCE_POLICY.json"])["expected_packages"]
    items = tomllib.loads(docs["Cargo.lock"])["package"]
    different = []
    for wanted in contracts:
        versions = [v["version"] for v in items if v["name"]==wanted["name"]]
        if versions!=[wanted["version"]]:
            different.append([wanted["name"],wanted["version"],versions])
    return dict(head=PR_HEAD,wal=accounting(),reviewed=len(contracts),lock_mismatch=different)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
