"""Post-run accounting, compatibility checks and deterministic mixture bounds.
This separate analysis cannot change a prediction or access a waveform."""
from pathlib import Path
from hashlib import sha256
import sys,json

def summarize(d):
    a=d['arms'];out={}
    if sum(x['n']for x in a.values())!=408:raise ValueError('count')
    if sum(sum(x['q38'])for x in a.values())!=d['calls']:raise ValueError('meter')
    def score(mode,key):
        stats=a[mode]['readers'][key]
        return tuple(stats[t]for t in ('correct','wrong','abstain'))
    for key in a['edited']['readers']:
        for mode,x in a.items():
            c,w,r=score(mode,key)
            mat=x['readers'][key]['matrix']
            n=x['n']
            assert c+w+r==n==sum(map(sum,mat))
            assert sum(mat[j][j]for j in range(10))==c
            assert sum(row[10]for row in mat)==r
            if mode not in ('parent','edited','external_old','external_verified'):assert sum(mat[10])==n
        paired=d['paired'][key]
        new=score('edited',key)
        assert list(map(sum,paired))==list(score('parent',key))
        assert list(map(sum,zip(*paired)))==list(new)
        c,w,r=[i/60 for i in new]
        # Each outside group is uniform within the experiment. The unknown
        # group mixing vector can place all mass on the hardest group.
        groups=('known','novel','near','silence','white','pure')
        rates={mode:score(mode,key)[1]/a[mode]['n']for mode in groups}
        mx=max(rates.values())
        # p is a stipulated (not fitted) prevalence of direct digits.
        def precision(p,f):
            den=p*(c+w)+(1-p)*f
            return p*c/den if den else None
        bounds={str(p):[precision(p,mx),precision(p,min(rates.values()))]for p in (.01,.1,.5)}
        twin=d['collisions'][key]
        q=twin['n'];tt=twin['correct_if_numeral'];fr=twin['false_if_homophone']
        assert 0<=tt<=fr<=q
        assert q==6*sum(d['equal_phoneme_plans'].values())
        out[key]=dict(
          net_gain_correct=new[0]-score('parent',key)[0],
          wrong_to_right=paired[1][0],abstain_to_right=paired[2][0],
          right_to_wrong=paired[0][1],right_to_abstain=paired[0][2],
          group_false_positive=rates,
          worst_and_best_precision_given_prevalence=bounds,
          balanced_aliased_correct=tt+q-fr,balanced_aliased_n=2*q,
          balanced_aliased_error_lower_bound=q)
    return out
if __name__=='__main__':
    path=Path(sys.argv[1]);d=json.loads(path.read_bytes())
    print(json.dumps(summarize(d),sort_keys=True,indent=2))
