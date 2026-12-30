"""Preserve original precommitment. Repair only the nested list submitted
to the frozen digit observer. Use the previously published lock digest as
the deterministic seed; the initial aborted random run saved no seed."""
from pathlib import Path
import sys,json,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import av_patch_blind as sealed
PIN='a61981987a8bfdf92c7d7cfef73a1ecaf6baac6a138b5f2c10bb206d68f956c3'

def both_styles(model,lib,root,rows):
    sealed.ref.need(len(rows)==2 and all(len(row)==10 and all(x.ndim==1 for x in row)for row in rows))
    out={}
    # The original single-style helper wrapped its argument in a second
    # outer list. The precommitted trial already provides two outer rows.
    sealed.ref.compare(out,model,lib,root,rows)
    return {k:dict(total=v['total'],correct=v['correct'],two=v['by_digit'][2])
            for k,v in out['frozen_digit_observer'].items()}

def resume(phone,elf):
    sealed.validate(PIN)
    sealed.observers=both_styles
    result=sealed.run(phone,elf,PIN,PIN)
    result['adapter_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    result['aborted_first_attempt']='failure in final observer layout (AttributeError: list has no astype); no score, seed or vote archive retained'
    result['seed_rule']='literal precommitted SHA-256 digest, no random redraw'
    return result

if __name__=='__main__':
    print(json.dumps(resume(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,sort_keys=True))
