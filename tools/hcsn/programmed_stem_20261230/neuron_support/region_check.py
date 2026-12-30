"""Reconstruct all regional products and count gain and loss at the same denominator."""
from pathlib import Path
import argparse,json,itertools,struct
import guard as G
import guard_check as C
import region as R
from calendar_form.contract import canonical,envelope,require
ROOT=G.ROOT
S=G.S


def exact_quadrants():
    count=0
    for p in itertools.product(range(17),repeat=4):
        for ns,scale in (((15,13,13,15),195),((16,16,16,16),16)):
            left=sum(n*t*t for n,t in zip(ns,p))*scale
            right=sum((n*t)**2*(scale//n) for n,t in zip(ns,p))
            require(left==right)
        count+=1
    require(count==83521)
    return count


def indicators(row,phase,branch):
    field=G.P.observation(row,phase,False)[:64]
    sums=[sum(v for i,v in enumerate(field) if 2*(i//32)+i%8//4==j) for j in range(4)]
    ns=(15,13,13,15) if phase==7 else (16,16,16,16)
    scale=195 if phase==7 else 16
    baseline=sum((scale//n)*s*s for n,s in zip(ns,sums,strict=True))
    energy=sum(v*v for v in field)*scale
    score=branch[6][0]*scale
    require(score<=energy and baseline<=energy)
    flags=int(energy>baseline)+2*int(score>baseline)
    require(flags!=2)
    return flags,struct.pack('<8i',*sums,energy,score,baseline,flags)


def compare(rows,pairs,anchor):
    require(anchor['input']==S.h(b''.join(rows)))
    witness=bytearray()
    outputs=[]
    for raw,pair in zip(rows,pairs,strict=True):
        mask=3
        for n,branch in zip((7,8),pair,strict=True):
            flags,values=indicators(raw,n,branch)
            mask &= flags
            witness.extend(values)
        decision,_=C.action(pair)
        old,primary=decision['old'],decision['new']
        outputs.append(dict(old=old,supported=primary,variation=primary if mask&1 else -1,
            dominance=primary if mask&2 else -1,dominance_only=old if mask&2 else -1))
    require(anchor['output']==S.h(witness))
    return outputs


def verify(home,public,write=False):
    raw=(ROOT/'REGION.json').read_bytes()
    record=json.loads(raw)
    require(record['lock']==R.lock() and record['sources']==R.O.source.verify(public))
    pred=json.loads((ROOT/'PREDICTIONS.json').read_bytes())
    main=json.loads((ROOT/'RESULTS.json').read_bytes())
    require(main['proof']==S.h((ROOT/'PREDICTIONS.json').read_bytes()))
    bank=R.O.sets(home,public)
    pairs=C.panels(bank,pred)
    bank['quadrants']=R.cases()
    tests=bank['quadrants']
    pairs['quadrants']=list(zip(C.scores(tests,7),C.scores(tests,8),strict=True))
    outputs={k:compare(rows,pairs[k],record['panels'][k]) for k,rows in bank.items()}
    labels={'semeion':R.O.source.labels(public),'optical':C.C.OLD_SCORE.labels(S.OPT,home)}
    summary={}
    for name,facts in outputs.items():
        ranked={}
        for key in facts[0]:
            values=[v[key] for v in facts]
            answered=sum(z>=0 for z in values)
            out=dict(answered=answered,refused=len(facts)-answered)
            if name in labels:
                out['correct']=sum(z==t for z,t in zip(values,labels[name],strict=True))
                out['error']=answered-out['correct']
            ranked[key]=out
        summary[name]=ranked
        if name!='quadrants':
            require(ranked['supported']==main['panels'][name]['methods']['new'])
        print(name,ranked['supported'],ranked['variation'],ranked['dominance'])
    require(summary['quadrants']['variation']['answered']==0)
    doc=envelope(external_actions=0,formal_ticks=0,exact_constant_blocks=exact_quadrants(),
        program=S.h(Path(__file__).read_bytes()),proof=S.h(raw),primary=S.h((ROOT/'RESULTS.json').read_bytes()),scores=summary)
    G.E.prior.save('REGION_RESULT',doc,write,ROOT)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',required=True,type=Path)
    p.add_argument('--public',required=True,type=Path)
    args=p.parse_args()
    verify(args.data,args.public)
