"""Reevaluate the fixed decision from the archived 44 control summaries per size."""
from pathlib import Path
import json,hashlib,math
P=Path(__file__).resolve().parent

def require(b):
    if not b:raise ValueError('PCM check failed')


def verify():
    for name in ['FREEZE.sha256','RESULTS.sha256']:
        for line in (P/name).read_text().splitlines():
            h,rel=line.split()
            require(hashlib.sha256((P/rel).read_bytes()).hexdigest()==h)
    r=json.loads((P/'test.json').read_bytes())
    require(r['speaker']=='yweweler' and r['targets']==180493 and len(r['results'])==2 and not r['actions'])
    require(r['native']['pairs']==18432 and r['native']['calls']==6)
    baseline=json.loads((P.parent/'causal_speech_audit_20261229/RESULT.json').read_bytes())['speech']
    power=baseline['silence']['mse']
    out={}
    for row,L in zip(r['results'],(32,64),strict=True):
        a=row['candidate']
        q=row['quality']
        require(row['L']==L and a['words']==128*L and a['peak_word_error']<.5 and a['wire_bytes_per_utterance']==6*L)
        require(a['normal']==a['matched_17'] and abs(a['silence']['mse']-power)<1e-12)
        require(abs(10*math.log10(power/q['mse'])-q['snr'])<1e-10)
        scores=row['controls']
        require(len(scores)==44)
        for k,v in scores.items():
            pair=v['pair']
            total=pair['wins']+pair['losses']
            require(0<=total<=64)
            p=min(1.,2.*sum(math.comb(total,i) for i in range(min(pair['wins'],pair['losses'])+1))/2**total)
            g=10*math.log10(v['quality']['mse']/q['mse'])
            require(abs(pair['snr_gain']-g)<1e-10 and p==pair['p'])
            require((g>.1 and pair['wins']>=48 and p<.05)==v['passed'])
        require(row['utility']==all(scores[k]['passed'] for k in ('silence','swapped','original','packed24_s4')))
        require(row['unique_value']==all(scores[k]['passed'] for k in ('direct_17','direct_24')))
        require(scores['direct_17']['pair']['peak']==0 and scores['direct_24']['pair']['losses']==64)
        out[str(2*L)]=dict(utility=row['utility'],unique_value=row['unique_value'],snr=q['snr'])
    return out

if __name__=='__main__':print(json.dumps(verify(),indent=2))
