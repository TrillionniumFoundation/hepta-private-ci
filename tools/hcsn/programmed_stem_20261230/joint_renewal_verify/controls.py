"""In-memory corruption tests. The source proofs are never opened for writing."""
from pathlib import Path
import copy
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from renewal_data import matrix,tables,read_manifest,read_proof,decode,SOURCE,check,emit
from renewal_defects import verify_defects
from renewal_chain import verify_one
from offline import verify
from recheck import process


def reject(caught,label,fn):
    try:
        fn()
    except ValueError as ex:
        caught[label] = str(ex)
        return
    raise AssertionError(label)


def faults():
    item = read_manifest()["cases"][0]
    proof,_ = read_proof(item)
    a,r,eps,eta,width = matrix(item,proof)
    tails,_ = tables(item["L"],proof)
    _,terms = verify_defects(proof,a,r,eps,eta)
    results = {}
    def fault(label,key,index,apply,fn):
        fresh = copy.deepcopy(proof)
        obj = fresh[key]
        for x in index[:-1]:
            obj = obj[x]
        obj[index[-1]] = apply(obj[index[-1]])
        reject(results,label,lambda:fn(fresh))
    def mat(z):
        matrix(item,z)
    def tab(z):
        tables(item["L"],z)
    def defects(z):
        verify_defects(z,a,r,eps,eta)
    def tape(z):
        verify_one(item,z,a,r,terms,tails,{},0)
    raw = (SOURCE/(item["key"]+".q48")).read_bytes()
    reject(results,"truncation",lambda:decode(raw[:-1],len(a)))
    inc = lambda v:v+1
    fault("reward","stored_reward",[0],inc,mat)
    fault("matrix","stored_matrix",[0,0],inc,mat)
    fault("interval","transitions",[0,0],lambda v:[v[1]+1,v[0]],mat)
    fault("one_step","reference",[1,0,1],inc,tab)
    fault("age","reference",[5,len(a)-3,1],inc,tab)
    fault("age_guard","limits",[8,-1],inc,tab)
    fault("ceiling","defect",[7,1],inc,defects)
    fault("cell","parts",[13,"cells"],inc,defects)
    fault("storage","parts",[10,"storage"],inc,defects)
    fault("floating","runs",[0,"rows",0,"forward"],lambda v:v+.1,tape)
    fault("tail_sum","runs",[0,"rows",0,"parts"],lambda v:v+10,tape)
    return results


if __name__=="__main__":
    data = process()
    totals = verify(data)
    caught = faults()
    print(totals,caught,flush=True)
    emit("CONTROLS.json",dict(verified=totals,rejected=caught,upstream_recomputed=False))
