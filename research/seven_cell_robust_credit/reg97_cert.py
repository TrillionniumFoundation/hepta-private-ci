"""Verify the infeasibility certificates directly with integers. No optimization library."""
from math import lcm
from pathlib import Path
import json,sys
from lineage_source import check,digest,wire


def verify(proof,vectors,labels,kind):
    check(proof["classes"]==8 and proof["width"]==9 and proof["terms"]==len(proof["items"])==10)
    rows={}
    scale=1
    for index,v in vectors.items():
        z=[float.fromhex(t).as_integer_ratio() for t in v]
        check(len(z)==9 and z[-1]==(1,1))
        for n,d in z:
            check(abs(n)<=d and (kind=="real" or 4096%d==0))
            scale=lcm(scale,d)
        rows[int(index)]=z
    sums=[[0]*9 for i in range(8)]
    involved=set()
    used=set()
    for index,number in proof["items"]:
        row,other=divmod(index,7)
        actual=labels[row]
        if other>=actual:
            other+=1
        check(0<=row<40 and row not in used and actual!=other and 0<=actual<8 and 0<=other<8)
        used.add(row)
        involved.update([actual,other])
        mass=int(number)
        check(mass>0)
        for j,(a,b) in enumerate(rows[row]):
            t=mass*a*(scale//b)
            sums[actual][j]+=t
            sums[other][j]-=t
    check(used==set(rows) and len(involved)==2 and not any(any(v) for v in sums))
    return dict(pair=sorted(involved),bits=scale.bit_length()-1,rows=sorted(used))


def run():
    all_proofs=json.loads(Path("reg97_proof.json").read_bytes())
    subset=json.loads(Path("reg97_witness.json").read_bytes())
    check(set(all_proofs)==set(subset)=={"20172","20175","20219","20255"})
    tests={k:{name:verify(v[name],subset[k][name],v["labels"],name) for name in ("real","fixed")}
           for k,v in all_proofs.items()}
    return dict(proof=digest(all_proofs),vectors=digest(subset),tests=tests)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
