"""Exact balanced Q24 assignment on one to four rows. Native code returns all maximizers."""
from hashlib import sha256
from itertools import permutations
import json,os
from pathlib import Path
from lineage_source import check
from lineage_arithmetic import sealed_load

Q=1<<24
RADIX=1<<27
BAD=(1<<64)-1
ORDER=tuple(permutations(range(4)))
HERE=Path(__file__).resolve().parent
MANIFEST="3ca9433ad881a27421b202bf5156424a88003a7fe06aeb3a300d3a93fd9c5213"


def encode(group):
    n=len(group)
    if not 1<=n<=4 or not all(len(x)==4 and all(type(p) is int and 0<=p<=Q for p in x) for x in group):
        raise ValueError("one to four full-width Q24 rows")
    x=[[group[i][j] if i<n and j<n else Q*int(i==j) for j in range(4)] for i in range(4)]
    d=[2*Q+x[i][j]-x[i][3]-x[3][j]+x[3][3] for i in range(3) for j in range(3)]
    check(all(0<=z<=4*Q for z in d))
    # Only three centered rows enter the native sum. Row 3 contributes a constant.
    offset=sum(r[3] for r in x)+sum(x[3])-4*x[3][3]-6*Q-(4-n)*Q
    return tuple(d[j]+RADIX*d[j+1] for j in range(0,8,2))+(d[-1],),offset


class Assignment:
    def __init__(self,native):
        record=(native/"manifest.json").read_bytes()
        check(sha256(record).hexdigest()==MANIFEST and record==(HERE/"reg120_native.json").read_bytes())
        item=json.loads(record)["artifacts"]["assignset"]
        check(item["source"]=="assignset.hepta")
        check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        self.handles=[]
        self.kernel=sealed_load(native/"assignset.so",item,self.handles,{"assignset":5})["assignset"]
        self.calls=0

    def solve(self,group):
        args,offset=encode(group)
        packed=self.kernel(*args)
        self.calls+=1
        check(packed!=BAD)
        score,mask=divmod(packed,Q)
        check(0<=score+offset<=len(group)*Q and mask>0)
        rank=(mask&-mask).bit_length()-1
        first=ORDER[rank]
        check(first[len(group):]==tuple(range(len(group),4)))
        return score+offset,mask,first[:len(group)]

    def assign(self,rows):
        answer=[]
        for base in range(0,len(rows),4):
            answer.extend(self.solve(rows[base:base+4])[2])
        return answer

    def close(self):
        while self.handles:
            os.close(self.handles.pop())
