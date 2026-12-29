"""Compare separate diagnostics only after matching them to the actual Rust job."""
from pathlib import Path
import argparse
import json
import re

from precision_job import make
from verify_live import OUT,CASES,FRAMES,checked,validate,words,check,need,sha

Q=1<<24
SCRIPTS={'SMALL':'7815029bdd2b597c66e5a7efc9bde8b1e3f61f636a5970719c91dbf0d88ade72',
         'HALF':'24cce9e9104e6334d534f18711abc239bf19588bb21854f53dbf09cede2573d1',
         'ONE':'438bb6aa9aa6fd915a6ebd38301cf80c007fc9ea60fe78671211903ae6826ec0'}


def next_forecast(s):
    return [2*x-Q for x in s[8:12]]+s[4:8]


def validate_path(rows,original):
    forecast=[0]*8
    prior=original['generations'][0]['start_state']
    need(len(rows)==4,'count')
    for i,row in enumerate(rows):
        g,t=divmod(i,2)
        age=original['generations'][g]
        need(row['weights']==age['weights_sha256'] and row['heads']==age['seven_heads_sha256']
             and row['generation']==g+1 and row['index']==t+1,'identity')
        scores=row['scores_q24']
        need(len(scores)==28 and all(type(x)==int and abs(x)<=8*Q for x in scores),'Q24')
        need(row['prediction_q24']==forecast and row['before']==prior,'carry')
        prior=row['after']
        forecast=next_forecast(scores)
        need(max(map(abs,forecast))<=8*Q and row['forward_micros']>0,'bounds')
        for k in ['before','after','hidden','state']:
            need(re.fullmatch('[0-9a-f]{64}',row[k]) and row[k]!='0'*64,k)


def verify_link(rows,recorded):
    need(len(rows)==len(recorded)==4,'four observations')
    for row,observed in zip(rows,recorded):
        scores=row['scores_q24']
        need(words(scores)==observed['scores'] and words(row['prediction_q24'])==observed['prediction']
             and words(next_forecast(scores))==observed['forecast'],'link to Rust scores')
        for k in ['generation','index','weights','heads','hidden','state','before','after']:
            need(row[k]==observed[k],'link to Rust '+k)


def delta(rows,reference):
    # Only empirical counts and maxima. No universal tolerance.
    def error(pairs):
        ds=[abs(x-y) for x,y in pairs]
        return dict(n=len(ds),different=sum(v!=0 for v in ds),max_q24=max(ds),max_abs=max(ds)/Q)
    def values(row):
        s=row['scores_q24']
        return [s,row['prediction_q24'],next_forecast(s)]
    result={}
    for i,name in enumerate(('scores','prediction','forecast')):
        result[name]=error((x,y) for a,b in zip(rows,reference) for x,y in zip(values(a)[i],values(b)[i]))
    result['head_max_q24']=[max(abs(x-y) for a,b in zip(rows,reference)
                                     for x,y in zip(a['scores_q24'][i:i+4],b['scores_q24'][i:i+4]))
                            for i in range(0,28,4)]
    result['equal_hidden']=sum(a['hidden']==b['hidden'] for a,b in zip(rows,reference))
    result['equal_state']=sum(a['state']==b['state'] for a,b in zip(rows,reference))
    result['equal_after']=sum(a['after']==b['after'] for a,b in zip(rows,reference))
    return result


def test_scale(repo,label,assets=None):
    size=CASES[label]
    if assets:
        need(sha(make(repo,assets,size))==SCRIPTS[label],'diagnostic source')
    original=json.loads(checked(repo/f'research/hcsn_physical_frames_20261229/{size}.json',FRAMES[size]))
    validate(repo,original)
    archived=[dict(s,hidden=s['hidden_sha256'],state=s['state_sha256'])
              for g in original['generations'] for s in g['steps']]
    job=json.loads((OUT/f'{label}.json').read_bytes())['diagnostics']['observed']
    diag=json.loads((OUT/f'DIAG_{label}.json').read_bytes())
    local=json.loads((OUT/f'WIDE_{label}.json').read_bytes())
    need(not local['owner'] and local['independent_decoding'] and diag['fixture'] and not diag['owner'],
         'diagnostic scope')
    for item in [diag,local]:
        need(all(item[k]==job[k] for k in ['size','plan','worker']),'identity')
    for rows in [diag['original'],diag['wide'],local['wide']]:
        validate_path(rows,original)
    verify_link(diag['original'],job['records'])
    def same(a,b):
        selected=lambda ex:{k:v for k,v in ex.items() if k!='forward_micros'}
        return [selected(x)==selected(y) for x,y in zip(a,b)]
    return dict(size=size,script=SCRIPTS[label],local_numpy=local['numpy'],peer_numpy=diag['numpy'],
                linked_to_live=4,original_across_hosts=delta(diag['original'],archived),
                wide_across_hosts=delta(diag['wide'],local['wide']),
                wide_equal_except_time=same(diag['wide'],local['wide']),
                wide_vs_original_local=delta(local['wide'],archived),
                peer_original_micros=[row['forward_micros'] for row in diag['original']],
                peer_wide_micros=[row['forward_micros'] for row in diag['wide']],
                local_decode_peak_bytes=local['peak_bytes'])


def report(repo,assets=None):
    check(repo)
    tests={label:test_scale(repo,label,assets) for label in CASES}
    return dict(profiles=tests,wide_is_distinct_arithmetic=True,wide_rust_executed_in_diagnostic=False,
                production=False,extrapolation=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('--assets',type=Path)
    a=p.parse_args()
    print(json.dumps(report(a.repo,a.assets),indent=2))
