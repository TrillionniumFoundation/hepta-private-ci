"""bAbI en v1.2 frozen release. Positional args: keras parlai private predictions out."""
import argparse,hashlib,json,os
from pathlib import Path
from babi_judge import score,verify,validate_input,check,jsonb,write_new,sha,EXPECTED_TEST
from babi_recheck import second

SEAL="01b52b4d0889ebae415f09b8cb5f22c87bae5f54c3fcef3e1014ee03246c6692"
PROGRAM="e033606e736760af641f4097dc1571a2dde59cccdb4632186576e03f40050b2a"
WEIGHTS="1285074ffedf516e216d8ea950ac8f1d67f91fa781300e1054917f108f2cc582"
PLAN="4e4d845ed1993a1e1c110c481e8a26de935b14d9"
EVIDENCE="e08a86b1e38cf7dbfe6d4a479ba700014c953a3c"
ARMS="seed visit main greedy early current static single ungrouped reset reverse host".split()
PAIRS="main/seed visit/seed main/visit main/greedy main/early main/current main/static main/single main/ungrouped main/reset main/reverse main/host".split()

def run(keras,parlai,private,folder,dest):
    m,arms=verify(folder,SEAL,PROGRAM)
    check(set(arms)==set(ARMS),"wrong arm roster")
    check(len(validate_input(keras,private))==20000,"unexpected input")
    check(sha(parlai.read_bytes())=="f7f0bee187efca0d81c3daac1b162cda4eb7f9505dee5ad6846eabbed3dbf92e","corpus identity")
    dest.mkdir(mode=0o700,exist_ok=False)
    write_new(dest/"story_seal.json",(folder/"seal.json").read_bytes())
    del arms
    scoredata=score(keras,private,folder,SEAL,PROGRAM,PAIRS)
    first=write_new(dest/"babi_primary.json",jsonb(scoredata))
    replay=json.loads((dest/"babi_primary.json").read_bytes())
    checked=second(parlai,folder,SEAL,PROGRAM,replay)
    secondhash=write_new(dest/"babi_independent.json",jsonb(checked))
    return {"proposal_commit":PLAN,"prediction_commit":EVIDENCE,"seal":SEAL,
            "program_declared_by_sha256":PROGRAM,"weight_commitment":WEIGHTS,
            "input":EXPECTED_TEST,"arms":ARMS,"contrasts":PAIRS,
            "primary":first,"independent":secondhash,"independent_passed":checked["checked"]}

if __name__=="__main__":
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for k in ["keras","parlai","private","predictions","out"]:
        p.add_argument(k,type=Path)
    a=p.parse_args()
    rec=run(a.keras,a.parlai,a.private,a.predictions,a.out)
    print(write_new(a.out/"babi_receipt.json",jsonb(rec)))
