"""Constructive same-parent, same-step, same-recent-suffix HIA intervention.
Separate from all seed-domain evaluations. Only actual selected bits are used.
"""
from pathlib import Path
from hashlib import sha256
import sys,os,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
os.environ['AV_PERIOD_DEPS']=str(Path(sys.argv[1]).resolve())
from av_posterior_gate import PosteriorSelector,g
from av_period_gate import pair_rows,read_mask,pack
from local_edit import rows_for
ID=tuple(range(7))
CYCLE=(1,2,0,3,4,5,6)
REV=(6,5,4,3,2,1,0)
need=g.need


def sequence(d):
    # d=31: zero at 0,31,62. d=32: zero at 30,31,62.
    return [int(i%d!=0) if d==31 else int(i%d not in (30,31)) for i in range(64)]


def invoke(sel,child,arm):
    answers=[]
    while (q:=sel.next_query()) is not None:
        i,j=q
        bit=int(child[i]==j)
        sel.observe(bit)
        answers.append((i,j,bit))
    x=sel.finish()
    need(x['action']==arm and x['child']==child and x['cost']==len(answers) and
        not x['replayed_queries'],'observed only')
    return x,answers


def history(d,engine):
    sel=PosteriorSelector(ID,'truth',engine=engine)
    audit=[]
    p=ID
    for y in sequence(d)[:-1]:
        arm=sel.begin()
        p=p if y else tuple(p[j] for j in CYCLE)
        item,answers=invoke(sel,p,arm)
        need(int(item['local'])==y,'causal label')
        audit.append(answers)
    need(sel.parent==ID and sel.round==63 and not sel.misses and
        read_mask(sel.hia_rows())==1<<(d-1),'unique lag')
    return sel.snapshot(),audit


def run(engine):
    pa,aa=history(31,engine)
    pb,ab=history(32,engine)
    A=pa['state']
    B=pb['state']
    diff=[k for k in A if A[k]!=B[k]]
    rows=[k for k,(u,v) in enumerate(zip(A['rows'],B['rows'])) if u!=v]
    need(diff==['rows'] and rows==[15],'single row')
    need(sequence(31)[31:63]==sequence(32)[31:63] and
         sum(sequence(31)[:-1])==sum(sequence(32)[:-1])==60,'matched support')
    common=0
    for u,v in zip(reversed(aa),reversed(ab)):
        if u!=v:break
        common+=1
    result=[]
    for target,own in [(31,pa),(32,pb)]:
        for donor,state in [(31,A),(32,B)]:
            # The unmodified valid checkpoint is restored first. Apply the treatment
            # only in memory. Never alter a saved receipt or the environment stream.
            s=PosteriorSelector.restore(own,engine,own['sha256'])
            changed=list(s.hia_rows())
            changed[15]=state['rows'][15]
            s._rows=tuple(changed)
            arm=s.begin()
            need(arm==int(donor==31),'row-dependent decision')
            next_target=ID if target==31 else REV
            item,obs=invoke(s,next_target,arm)
            result.append(dict(history=target,row_owner=donor,chosen=arm,calls=len(obs),
                bits=sha256(pack(obs)).hexdigest(),terminal=sha256(pack(rows_for(item['child']))).hexdigest(),
                reset=item['reset'],wrong_class_change=item['wrong']))
    need([r['calls'] for r in result]==[7,12,33,27],'cost witness')
    return dict(generations_before=63,local_before=60,common_label_suffix=32,common_query_suffix=common,
         shared_past=A['past'],row_index=15,row31=A['rows'][15],row32=B['rows'][15],results=result,
         hia_calls=engine.calls,history_digests=[sha256(pack(x)).hexdigest() for x in (aa,ab)],
         observed_only=True,application=False,external_actions=0)


if __name__=='__main__':
    e=g.h.CarryNative() if len(sys.argv)>2 and sys.argv[2]=='native' else g.h.CarryAssembly()
    print(json.dumps(run(e),sort_keys=True,indent=1))
