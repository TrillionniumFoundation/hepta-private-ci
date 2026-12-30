"""Integer countercheck on the finite UI family. This script does not run HIA, the JVM or the model."""
import itertools
import json
from pathlib import Path
import sys
from mobile_next_trial import STATIONS,SEED,fixture,canonical,digest,check
from mobile_next_verify import verify

WEIGHTS=(170,3,2,85,62,25,30,15,20,8,-145,-335,-180,-1)


def form(kind,i,j):
    slot={'normal':i,'redirect':j,'partial':i,'duplicate':i,'zero_head':i,
          'save':6,'undo':7,'again':7}[kind]
    editing=slot<6
    fs=[]
    for k in range(8):
        same=(k==slot or (kind=='duplicate' and k==j))
        exact=int(same and kind!='partial')
        overlap=100*exact+(50 if same and kind=='partial' else 0)
        fs.append([exact,overlap,overlap,exact,1,int(k>=6),int(editing and k<6),0,0,0,0,0,0,k])
    scores=[sum(w*x for w,x in zip(WEIGHTS,f,strict=True)) for f in fs]
    order=sorted(range(8),key=lambda k:-scores[k])
    winner,second=order[:2]
    gap=scores[winner]-scores[second]
    old=winner if scores[winner]>=190 and gap>=1 else -1
    new=winner if old>=0 and gap>=16 and fs[winner][0] and (winner<6)==editing and kind!='again' else -1
    return dict(features=fs,scores=scores,old=old,new=new,gap=gap)


def permutations():
    words=' '.join(STATIONS).lower().split()
    check(len(words)==len(set(words))==12 and not {'annex','save','undo'}&set(words),'lexical profile')
    check(all(len(s.split())==2 for s in STATIONS),'station words')
    table={}
    out={}
    for kind in ('normal','redirect','partial','duplicate','save','undo','again'):
        table[kind]={(i,j):form(kind,i,j) for i,j in itertools.permutations(range(6),2)}
        gaps=[v['gap'] for v in table[kind].values()]
        out[kind]=dict(n=0,old_proposals=0,revised_proposals=0,gap_min=min(gaps),gap_max=max(gaps))
    for layout in itertools.permutations(range(6)):
        for target in range(6):
            i,j=layout.index(target),layout.index((target+1)%6)
            expected={'normal':i,'redirect':j,'partial':-1,'duplicate':-1,'save':6,'undo':7,'again':-1}
            for k,v in expected.items():
                rec=table[k][i,j]
                check(rec['new']==v and rec['old']>=0,'unexpected decision')
                if k=='duplicate':
                    check(rec['old']==min(i,j),'different duplicate preference')
                out[k]['n']+=1
                out[k]['old_proposals']+=int(rec['old']>=0)
                out[k]['revised_proposals']+=int(rec['new']>=0)
    return out


def compare(report):
    verify(report)
    n=decoded=0
    for log in report['plans']:
        mode=log['mode']
        _,i,j,_=fixture(SEED,log['case'],mode)
        for stage in ('edit','save','undo','again'):
            if stage not in log:
                continue
            t=log[stage]
            k=mode if stage=='edit' else stage
            ref=form(k,i,j)
            check(t['features']==digest(canonical(ref['features'])),'feature transcript')
            n+=1
            if k=='zero_head':
                check('scores' not in t,'zero projection decoded')
                continue
            check(t['scores']==ref['scores'] and t['old']==ref['old'] and
                  t.get('index',-1)==ref['new'],'decision transcript')
            decoded+=8
    check(n==66 and decoded==480,'feature count')
    return dict(feature_hashes=n,independent_score_checks=decoded)


if __name__=='__main__':
    output=dict(integer_only=True,layouts=permutations())
    if len(sys.argv)>1:
        output['trace']=compare(json.loads(Path(sys.argv[1]).read_bytes()))
    print(json.dumps(output,sort_keys=True))
