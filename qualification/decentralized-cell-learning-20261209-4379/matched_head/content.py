"""Content score oracle with exact rational normal equations and no positional index."""
from pathlib import Path
from itertools import permutations
from fractions import Fraction as F
from collections import Counter
import json, lzma, sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'observed_action_stream'))
from observe_id_join import source, read
from evaluate import digest, run_public
from slots import visible, Circuit


def key_features(model, text, code):
    return Counter(model.entries(text, code))


def solve(fit, label, topology):
    c = Circuit(topology)
    design = []
    for (_, obs, *_), a in zip(fit, label, strict=True):
        text, actions = visible(obs)
        phi = [key_features(c, text, actions[j]) for j in 'ABCD']
        keys = set().union(*(v.keys() for v in phi))
        for j in range(4):
            vec = {key: F(phi[j][key]) - F(sum(v[key] for v in phi), 4) for key in keys}
            design.append((vec, F(int('ABCD'[j] == a)) - F(1,4)))
    basis = sorted(set().union(*(row for row,_ in design)), key=repr)
    p = len(basis)
    rows = []
    for i,k in enumerate(basis):
        gram = [sum(x.get(k,0)*x.get(t,0) for x,_ in design)+F(2*int(i==j))
                for j,t in enumerate(basis)]
        rows.append(gram + [sum(x.get(k,0)*y for x,y in design)])
    # SPD elimination. The design uses fit vocabulary only.
    system = [r.copy() for r in rows]
    for i in range(p):
        pivot = rows[i][i]
        assert pivot>0
        rows[i] = [v/pivot for v in rows[i]]
        for j in range(p):
            if i==j:
                continue
            m=rows[j][i]
            if m:
                rows[j] = [a-m*b for a,b in zip(rows[j],rows[i],strict=True)]
    weights = [row[-1] for row in rows]
    assert all(sum(x*y for x,y in zip(r[:-1],weights,strict=True))==r[-1] for r in system)
    return c, dict(zip(basis,weights,strict=True))


def choose(c,w,text,actions):
    scores = {j:sum((n*w.get(t,F(0)) for t,n in key_features(c,text,a).items()),F(0))
              for j,a in actions.items()}
    best = max(scores.values())
    out = [j for j in scores if scores[j]==best]
    return (out[0] if len(out)==1 else None),[str(scores[k]) for k in 'ABCD']

def main(path):
    q=Path(__file__).resolve().parent
    fit,test=source(path)
    prev=q.parent/'observed_action_stream'
    readback=lambda p,h:json.loads(lzma.decompress(read(p,h)))
    old=readback(prev/'ID_JOIN_RESULT.json.xz','d700443862d06e3f3de537806b428239450bf0f7588b62a5bc71ba0657e9d68e')
    ex=readback(prev/'LAST_RESULT.json.xz','7315f1d095fd6005f3532f8d479896a2a679ef6227ab2469e5d28a70b03126d5')
    bp=readback(q/'MATCHED_RESULT.json.xz','438bb59345b8f1d71242a2e2966adb822b0f156cfb606da236f9cd6221290c13')
    labels={'proposal':[r[-1] for r in fit],
            'observed_positive':[r['observed_positive'] for r in ex['extended']]}
    assert [x[0] for x in fit]==[x['task'] for x in ex['extended']]
    choices={}
    for target,y in labels.items():
        fixed=next(r for r in bp['conditions'] if r['width']==3072 and r['lambda']==2 and r['target']==target)
        picks=['ABCD'[j] for j in fixed['methods']['dual']['choices']]
        choices[target+'_fixed_index']={'picks':picks,'same_content_permutations':48}
        for topology in ['whole','factorized','shared']:
            c,w=solve(fit,y,topology)
            chosen,scores,checks=[],[],0
            for _,obs,*_ in test:
                text,actions=visible(obs)
                a,score=choose(c,w,text,actions)
                chosen.append(a)
                scores.append(score)
                assert len(set(actions.values()))==4
                for perm in permutations('ABCD'):
                    ordered=dict(zip('ABCD',[actions[k] for k in perm],strict=True))
                    b,_=choose(c,w,text,ordered)
                    assert ((a is None and b is None) or
                            (a is not None and b is not None and ordered[b]==actions[a]))
                    checks+=1
            choices[target+'_'+topology]={'picks':chosen,'equivariance_checks_including_abstain':checks,
                'basis':len(w),'coefficients':[[repr(k),str(v)] for k,v in w.items()],'scores':scores}
    frozen=digest(choices)
    lookup={(row['task'],row['choice']):row['public'] for a in old['arms'].values()
            for row in a['select'] if row['choice'] is not None}
    for rid,choice,s in ex['additional_select_probes']:
        lookup[(rid,choice)]=s
    fresh=[]
    summaries={}
    for name,result in choices.items():
        n=correct=0
        for (rid,obs,*_),a in zip(test,result['picks'],strict=True):
            if a is None:
                continue
            if (rid,a) not in lookup:
                lookup[(rid,a)]=run_public(obs,a)
                fresh.append([rid,a,lookup[(rid,a)]])
            n+=1
            correct+=all(lookup[(rid,a)])
        summaries[name]=[n,correct,2*n+correct]
    assert frozen==digest(choices)
    print(json.dumps({'schema':'hepta.content-readout.v1','sealed':frozen,'predictions':choices,
        'attempt_pass_steps':summaries,'additional_probes':fresh,'new_users':0,'new_encodings':0},indent=2))


if __name__=='__main__':
    main(Path(sys.argv[1]))
