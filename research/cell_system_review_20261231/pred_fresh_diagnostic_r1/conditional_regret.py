"""Post-hoc descriptive Bayes regret over existing saved histories only.

For a true Bernoulli conditional probability r and an estimate q, conditional
expected excess NLL is KL(Ber(r)||Ber(q)); excess Brier is (r-q)^2. A realized
positive/negative action has excess 0-1 loss (1-r or r) - min(r,1-r).
These identities require the privileged true-model oracle. This analysis is
not a new frozen metric, fresh evaluation, parameter attribution or adoption.
"""
import json
import math
from pathlib import Path
import time
import zipfile
from read_saved_outputs import ROOT, RAW_SHA, METHODS, SHAPES, array_read, sha

def kl(r,q):
    assert 0 < r < 1 and 0 < q < 1
    return math.fsum((r*(math.log(r)-math.log(q)),(1-r)*(math.log1p(-r)-math.log1p(-q))))

def main():
    start=time.monotonic()
    assert sha((ROOT/'RAW.zip').read_bytes()) == RAW_SHA
    with zipfile.ZipFile(ROOT/'RAW.zip') as z:
        rows=[json.loads(x) for x in z.read('INPUTS.jsonl').splitlines()]
        arrays={n:array_read(z.read(n),SHAPES[n]) for n in
            ('forecast.npy','oracle_forecast.npy','oracle_posterior.npy','outputs.npy')}
    assert len(rows)==256
    scores=[];shift=0.0
    names=('observation_nll_regret','observation_brier_regret','latent_nll_regret',
           'latent_brier_regret','latent_classification_regret')
    minima={n:float('inf') for n in names}
    for i,row in enumerate(rows):
        values={}
        for m,method in enumerate(METHODS):
            terms={n:[] for n in names}
            for t in range(64):
                f=arrays['forecast.npy'][(m*256+i)*64+t]
                rf=arrays['oracle_forecast.npy'][i*64+t]
                rp=arrays['oracle_posterior.npy'][i*65+t+1]
                offset=((m*256+i)*64+t)*2
                pos,neg=arrays['outputs.npy'][offset:offset+2]
                assert pos>0 and neg>0 and abs(pos+neg-1)<=1e-12
                # Normalize only derived analysis probabilities, never saved
                # scores or the actor. Preserve its exact pos>neg decision.
                q=pos/(pos+neg);shift=max(shift,abs(q-pos))
                terms[names[0]].append(kl(rf,f))
                terms[names[1]].append((rf-f)**2)
                terms[names[2]].append(kl(rp,q))
                terms[names[3]].append((rp-q)**2)
                risk=1-rp if pos>neg else rp
                terms[names[4]].append(risk-min(rp,1-rp))
            for n in names:minima[n]=min(minima[n],min(terms[n]))
            values[method]={n:math.fsum(v)/64 for n,v in terms.items()}
            values[method]['terminal_classification_regret']=terms[names[4]][-1]
        scores.append(dict(family=row['family'],pair=row['pair'],mirror=row['mirror'],values=values))
    means={}
    for family in ('markov_iid','markov_high_hazard'):
        pairs=[]
        for pair in range(64):
            twins=[r for r in scores if r['family']==family and r['pair']==pair]
            assert [r['mirror'] for r in twins]==[1,-1]
            pairs.append({m:{n:math.fsum(r['values'][m][n] for r in twins)/2
                             for n in twins[0]['values'][m]} for m in METHODS})
        means[family]={m:{n:math.fsum(r[m][n] for r in pairs)/64 for n in pairs[0][m]} for m in METHODS}
        means[family]['rho_1_128_minus_rho_0']={n:means[family][METHODS[0]][n]-means[family][METHODS[1]][n]
                                              for n in pairs[0][METHODS[0]]}
    assert min(minima.values())>=-1e-14
    report=dict(schema='hepta.pred_fresh_r1.posthoc_saved_conditional_regret.v1',
        status='completed_saved_output_analysis',preregistered=False,descriptive_only=True,
        source_sha256=sha(Path(__file__).read_bytes()),raw_archive_sha256=RAW_SHA,
        helper_sha256=sha((ROOT/'read_saved_outputs.py').read_bytes()),
        uses_privileged_true_parameter_oracle=True,independent_seed_pairs_per_family=64,
        methods=list(METHODS),means=means,per_stream=scores,
        minimum_per_history_regrets_without_clipping=minima,
        maximum_probability_shift_from_F64_readout_normalization=shift,
        original_actor_decisions_preserved=True,new_actor_imports=0,new_model_calls=0,
        new_random_trajectories=0,new_HIA_or_native_calls=0,production_adoption=False,
        conclusions_scope='Conditional identities averaged over saved histories under the fixed true model; not unconditional performance, parameter-only causation or a new adoption gate.',
        elapsed_analysis_seconds_before_publication=time.monotonic()-start)
    with (ROOT/'POSTHOC_CONDITIONAL_REGRET.json').open('x') as f:
        json.dump(report,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({k:v for k,v in report.items() if k!='per_stream'},sort_keys=True))

if __name__=='__main__':main()
