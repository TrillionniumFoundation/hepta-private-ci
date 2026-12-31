"""Read-only, standard-library consistency checks. No recordings or NumPy."""
from pathlib import Path
import hashlib,base64,zlib,struct,json,math

D=Path(__file__).resolve().parent


def need(ok):
    if not ok:raise ValueError('inconsistent digit evidence')


def sha(data):return hashlib.sha256(data).hexdigest()


def data(name):return json.loads((D/(name+'.json')).read_bytes())


def run():
    rows=(D/'FREEZE.sha256').read_text().splitlines()
    for line in rows:
        digest,name=line.split()
        need(sha((D/name).read_bytes())==digest)
    heads=data('HEADS')
    for k in ('main','small'):
        binary=base64.b64decode((D/(k.upper()+'.b64')).read_text().strip(),validate=True)
        if k=='main':binary=zlib.decompress(binary)
        else:
            need(binary[:4]==b'LST1'and sha(binary[:1120])==binary[1120:].hex())
            need(data('PACKET')['hash']==sha(binary))
        need(sha(binary)==heads[k]['sha256']and len(binary)==heads[k]['bytes'])
    pred=data('PREDICT')
    scores=data('SCORES')
    inf=data('INFLUENCE')
    cert=data('RESIDUAL')
    effects=data('HISTORY')
    need(scores['predictions']==sha((D/'PREDICT.json').read_bytes()))
    need(len(set(pred['missing']))+pred['n']==480 and scores['n']==pred['n'])
    n=pred['n']
    need(all(v['n']==n and v['mismatch']==0 for v in pred['transport'].values()))
    need(len(pred['signatures'])==2*16*3)
    for task,t in scores['scores'].items():
        need(len(t)==16)
        for k,row in t.items():
            mat=row['confusion']
            need(len(mat)==10 and all(len(col)==10 for col in mat))
            need(sum(sum(col)for col in mat)==n)
            need(row['forced']==sum(mat[i][i]for i in range(10)))
            need(row['correct']+row['wrong']+row['refused']==n)
            need(row['correct']<=row['forced'] and row['wrong']<=n-row['forced'])
            need(row['screened']<=row['refused'])
            need(row['covered75']['n']==.75*n)
            need(0<=row['covered75']['correct']<=.75*n)
            if n==480:
                need(all(sum(col)==48 for col in mat))
                need(sum(row['by_group'])==48)
                need(sum(i*z for i,z in enumerate(row['by_group']))==row['forced'])
            for ref in ('native','old','small'):
                a=row['minus_'+ref]
                diff=row['forced']-t[ref]['forced']
                need(a['wins']-a['losses']==diff)
                need(abs(a['delta_pp']-100*diff/n)<1.e-9)
                need(sum(a['group_wtl'])==scores['sources'])
                need(0<=a['wins']+a['losses']<=n-a['same_candidate_forced'])
        for key,r in inf[task].items():
            lhs,rhs=key.split('_minus_')
            if lhs=='main':lhs='native'
            need(r['net']==t[lhs]['forced']-t[rhs]['forced'])
            need(sum(r['by_digit'])==r['net'])
            need(r['by_digit']==[t[lhs]['confusion'][i][i]-t[rhs]['confusion'][i][i]for i in range(10)])
            delta=sorted(int(k)for k,count in r['histogram'].items()for _ in range(count))
            need(sum(delta)==r['net']and len(delta)==scores['sources'])
            for b,pair in r.get('source_deletions',{}).items():
                b=int(b)
                need(pair==[sum(delta[:-b]),sum(delta[b:])])
        for k in ('native','small'):
            q=cert[task][k]
            need(q['n']==n and q['max_observed']<=q['max_bound']+1.e-10)
            need(q['score_pin']==pred['signatures'][task+'_'+k+'__z'])
            need(q['calls_answer']+q['calls_unknown']==q['stable_interface'])
            need(q['stable_interface']+q['changed_interface']<=n)
            need(q['stable_top']+q['changed_top']<=n)
        need(effects[task]['identity_error']<5.e-14)
        need(t['small']['minus_small']['wins']==0)
        need(t['small_f64']['minus_small']['same_candidate_forced']==n-cert[task]['small']['changed_top'])
    for k,p in inf['clean_minus_noise'].items():
        need(p['net']==scores['scores']['clean'][k]['forced']-scores['scores']['noise'][k]['forced'])
    return dict(rows=n,locked=len(rows),matrices=2*16,score_vectors=2*16*n,
                complete_speakers=scores['scores']['clean']['native']['complete_groups'],
                holdout_wave_digest=pred['source'])


if __name__=='__main__':
    print(json.dumps(run(),indent=1,sort_keys=True))
