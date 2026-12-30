"""Retrospective nonexpansion edit of the router, plus bitwise rollback checks."""
from grade import *
from clock import prod
import itertools
def intersect(bits):
    # All role coordinates are binary and the join is an exact HIA product.
    a=1
    for b in bits:
        guard(type(b)==int and b in (0,1))
        a=prod(a,b)
    return a
def conserve(src,base,after):
    start=C.CALLS
    for v in itertools.product(range(2),repeat=5):
        guard(intersect(v)==int(all(v)))
    proof=C.CALLS-start
    data,h=load(src)
    a=open_parent(base)
    d=json.loads(after.read_bytes())
    ref=json.loads((ROOT/'RESULTS.json').read_bytes())
    guard(a['input']==d['source']==h and d['profile']==lock()==ref['profile'])
    guard(d['decisions']==ref['decisions']==digest(encode(d['rows'])))
    groups=defaultdict(Counter)
    for i,(doc,block,edits) in enumerate(zip(data,a['batches'],d['rows'],strict=True)):
        m=Matrix(*visible(doc['conversation']))
        for q,row,(trigger,replies) in zip(doc['qa'],block['rows'],edits,strict=True):
            _,j,b,z,allow=row[ARMS.index('field')]
            before=norm(' '.join(m.tokens[j][b:z])) if allow else ()
            parent=(allow,before)
            gold=norm(q.get('answer','')) if q['category']!=5 else ()
            old=int(bool(allow and gold and before==gold))
            for name in HEADS:
                cand=replies.get(name)
                gate=int(cand is not None and cand[3])
                write=intersect([allow,gate])
                guard(write==int(bool(allow and gate)))
                after_value=norm(cand[0]) if write else before
                new=(allow,after_value)
                log=parent if write else None
                undo=log if write else new
                guard(undo==parent)
                now=int(bool(allow and gold and after_value==gold))
                loss=old-now
                gain=now-old
                groups[name].update(accept=allow,negative=int(allow and not gold),rewrite=write,correct=now,wrong=allow-now,
                                    utility=5*now-4*allow,gain=int(gain>0),loss=int(loss>0),
                                    new_error_bit=int(allow and loss>0),corrected=int(gain>0),
                                    neg_rewrite=int(write and not gold),other_wrong_rewrite=int(write and not now and not old and before!=after_value),
                                    identical=int(write and before==after_value),rollback=int(undo==parent))
    for k,v in groups.items():
        guard(v['accept']==1211 and v['negative']==249 and v['rollback']==1986)
        guard(v['utility']-ref['old_utility']==5*(v['gain']-v['loss']))
    guard(groups['direct']==groups['field'])
    return dict(groups=dict(groups),decisions=ref['decisions'],parent=EXPECTED,word_product_calls=C.CALLS-start-proof,
                proof_calls=proof,program=digest(Path(__file__).read_bytes()),external_actions=0)
if __name__=='__main__':print(json.dumps(conserve(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
