"""Same v8 terminal and v9 packet engine. Additional v9 six-logit accumulator."""
from pathlib import Path
from collections import Counter
from functools import lru_cache
import argparse,hashlib,json,os,sys,time,gzip
HERE=Path(__file__).resolve().parent
NAMES=['r2q_rank.py','r2q_vote.py','r2q_vote.hepta','r2q_edit.py','r2q_frame.py','r2q_policy.py',
       'r2q_check.py','r2q_main.py','r2q_judge.py','r2q_alt.py','r2q_edit.json','r2q_child.json']
def lock(a):
    import rq_main as base
    from r2q_policy import ARMS,TEST
    from sheet_split import sha
    return dict(parent=base.bind(a),files={n:sha((HERE/n).read_bytes())for n in NAMES},arms=list(ARMS),tests=list(TEST))
def bind(a):
    from sheet_split import sha,check
    raw=(HERE/'r2q_lock.json').read_bytes()
    check(json.loads(raw)==lock(a),'source')
    return sha(raw)
def load(a):
    import rq_main as base
    from r2q_vote import Vote,VoteVM,serialize
    from sheet_split import check
    head,artifact=base.load(a)
    vm=VoteVM(a.deps)
    patch=json.loads((HERE/'r2q_child.json').read_bytes())
    update=json.loads((HERE/'r2q_edit.json').read_bytes())
    check(update['old']==update['rollback']==serialize()['digest']and update['new']==patch['digest'],'lineage')
    return head,Vote(patch,vm),Vote(serialize(),vm),artifact
def predict(a,h):
    from r2q_policy import infer,ARMS
    from r2q_frame import frame
    from rq_slots import columns
    from sheet_split import canonical,sha,write,check
    started=time.process_time()
    head,child,parent,compiled=load(a)
    table,questions,groups,meta=frame(a.data,a.split)
    lookup=lru_cache(maxsize=512)(lambda k:columns(table[k]))
    stats=Counter();changed=Counter();drift=Counter();acc=hashlib.sha256()
    rejected=0
    path=a.out/'private_predictions.jsonl.gz'
    with path.open('xb')as f,gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0,compresslevel=3)as g:
        for k,text in questions:
            try:
                proposal,gap,size=infer(lookup(k),text,head,child,parent)
                # If every active coefficient changes by <1/4, gap>=size/2 preserves argmax.
                drift['ties']+=gap==0
                drift['under_quarter']+=gap*2>=size
                drift['under_half']+=gap>=size
                drift['positive']+=gap>0
            except (OverflowError,ValueError)as e:
                if str(e)not in ('text','data','schema'):raise
                proposal=dict.fromkeys(ARMS);rejected+=1
            stats.update(k for k in ARMS if proposal[k]is not None)
            changed.update(k for k in ARMS if proposal[k]!=proposal['edited'])
            line=canonical(proposal).rstrip(b'\n')+b'\n'
            g.write(line);acc.update(line)
    check(stats['gate']==stats['strict']+stats['added'],'gate count')
    record=dict(protocol=h,split=a.split,data=meta,compiled=compiled,clock=head.bank.details(),engine=head.hia.details(),
           accumulator=child.vm.details(),predictions=acc.hexdigest(),issued=stats,vs_main=changed,
           raw_margin=drift,unsupported=rejected)
    print('seal',write(a.out/'r2q_seal.json',record))
    print('cpu',round(time.process_time()-started,3))
    print(json.dumps(record))
def main():
    p=argparse.ArgumentParser()
    p.add_argument('method',choices=['init','probe','predict','score','alt'])
    for key in ('sheet','legacy','clock','direct','tools','data','deps','out'):
        p.add_argument('--'+key,required=True,type=Path)
    p.add_argument('--split',choices=['dev','train'],default='dev')
    p.add_argument('--pin',default=None)
    run(p.parse_args())
def run(a):
    os.umask(0o077)
    sys.path[:0]=[str(p.resolve())for p in (HERE,a.legacy,a.sheet,a.direct,a.clock,a.tools)]
    from sheet_split import check,write
    import rq_main as base
    if a.method=='init':
        base.bind(a)
        from r2q_edit import train
        child,update=train(a.data,a.legacy)
        write(HERE/'r2q_child.json',child)
        write(HERE/'r2q_edit.json',update)
        print(write(HERE/'r2q_lock.json',lock(a)))
        return
    h=bind(a)
    if a.method in ('predict','probe'):
        a.out.mkdir(mode=0o700)
        if a.method=='predict':predict(a,h)
        else:
            from r2q_check import probe
            probe(*load(a),a.out,h)
    else:
        if a.method=='score':
            from r2q_judge import score
            score(a,h)
        else:
            from r2q_alt import second
            second(a,h)
if __name__=='__main__':main()
