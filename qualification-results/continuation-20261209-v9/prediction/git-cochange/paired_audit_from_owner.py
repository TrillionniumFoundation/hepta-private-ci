"""Reconstruct the frozen outcomes and error counts from each individual Git receipt."""
from collections import Counter
from fractions import Fraction
import hashlib,json,math
from pathlib import Path
import statistics

def get(path):return json.loads(path.read_bytes())

def main():
    root=Path(__file__).resolve().parent
    ext=root/'external-actions';scores=get(ext/'RESULT.json');cases=get(ext/'CASES.json')
    ledger=[json.loads(s) for s in (ext/'CALLS.jsonl').read_text().splitlines()]
    ids=[x['pid'] for x in ledger];assert len(ids)==len(set(ids))==502
    rows={a:{e['event']:e for e in ledger if e['arm']==a} for a in {q['arm'] for q in ledger}}
    truth=rows['independent_census'];assert len(truth)==75
    table={}; model_errors={};losses={}
    for arm,items in cases.items():
        owner=rows.get(arm,{})
        assert set(owner)=={s['event'] for s in items if s['check']}
        matrix=Counter();sq=[]
        for r in items:
            k=r['event'];y=int(truth[k]['observed_extra']);assert y==r['owner_target']
            if k in owner:
                assert owner[k]['source_sha256']==truth[k]['source_sha256'] and owner[k]['observed_extra']==bool(y)
            assert (r['forecast']>=.25)==r['check']
            matrix[(int(r['check']),y)]+=1
            sq.append((float(r['forecast'])-y)**2)
        assert abs(statistics.mean(sq)-scores['arms'][arm]['brier'])<1e-14
        table[arm]=dict(checked_positive=matrix[1,1],checked_negative=matrix[1,0],missed=matrix[0,1],skipped_negative=matrix[0,0],
                        cost_at_quarter=str(Fraction(matrix[1,1]+matrix[1,0],4)+matrix[0,1]),
                        extra_cost_vs_perfect=str(Fraction(matrix[1,0],4)+Fraction(3*matrix[0,1],4)))
        losses[arm]=sq
    diffs=[b-a for a,b in zip(losses['hcsn.full'],losses['ordinary.flat_history'])]
    blocks=[statistics.mean(diffs[s:s+8]) for s in range(0,75,8)]
    assert max(abs(a-b) for a,b in zip(blocks,scores['paired_blocks']))<1e-12
    w=sum(x>0 for x in blocks);l=sum(x<0 for x in blocks)
    one_sided=Fraction(sum(math.comb(w+l,j) for j in range(w,w+l+1)),2**(w+l))
    assert str(one_sided)==scores['paired_test']['one_sided_p']
    original=get(root/'owner'/'ALL-TARGETS.json');ids=sorted(original);assert len(ids)==369 and hashlib.sha256((root/'owner'/'ALL-TARGETS.json').read_bytes()).hexdigest()==scores['source']
    train={k:original[k]['y'] for k in ids[:221]};valid={k:original[k]['y'] for k in ids[221:294]}
    calprior=Fraction(sum(valid.values())+1,len(valid)+2)
    ys=[int(e['observed_extra']) for e in truth.values()]
    prior_brier=sum((calprior-y)**2 for y in ys)/len(ys)
    assert calprior>=Fraction(1,4)
    posthoc=dict(training=[sum(train.values()),len(train)],calibration=[sum(valid.values()),len(valid)],confirmation=[sum(ys),len(ys)],
        calibration_only_prior=str(calprior),calibration_prior_brier=float(prior_brier),calibration_prior_exact_brier=str(prior_brier),
        action_equivalent_to_original='always_check',new_git_calls_for_this_recalculation=0)
    out=dict(scientific_commits=75,owner_processes=502,checks_by_code=table,paired_sign_p=str(one_sided),mean_brier_advantage_vs_flat=statistics.mean(diffs),
                paid_cost_affine_full_minus_flat='5*c-4',paid_cost_affine_full_minus_always='2-8*c',fixed_decisions_only=True,diagnostic=posthoc)
    print(json.dumps(out,sort_keys=True,indent=2))
if __name__=='__main__':main()
