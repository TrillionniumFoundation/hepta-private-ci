"""Read the 19-commit public delta from files named by blob id. Never execute fetched code."""
from pathlib import Path
from collections import Counter
import json,sys,hashlib,math


def check(ok,label):
    if not ok:raise ValueError(label)


def review(root):
    files=json.loads((root/'files.json').read_bytes())
    commits=json.loads((root/'commits.json').read_bytes())
    check(len(files)==115 and len(commits)==19 and commits[-1][0]=='f8348ee430fcb6ec201c673b10bda82125c4d060','range')
    for name in ('files.json','commits.json'):
        check((root/name).read_bytes()==Path(__file__).with_name(name).read_bytes(),'frozen manifest')
    previous='c723cb5ca5a3332da5dcca52129198a59507875b'
    for sha,tree,parents in commits:
        check(parents==[previous],'linear history')
        previous=sha
    check(len({f['filename'] for f in files})==len(files),'path duplicates')
    for f in files:
        b=(root/f['sha']).read_bytes()
        check(hashlib.sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest()==f['sha'],'git object')
    def get(suffix):
        ids=[f['sha'] for f in files if f['filename'].endswith('/'+suffix)]
        check(len(ids)==1,'source identity')
        return json.loads((root/ids[0]).read_bytes())
    src=get('FSDD_RECORDING_PINS.json')
    check(len(src['records'])==src['record_count']==3000 and len({e[0] for e in src['records']})==3000,'names')
    check(sum(e[1] for e in src['records'])==src['record_bytes'],'raw bytes')
    agg=get('actual_rog_v2/results/AGGREGATE.json')
    series=dict(**agg['baselines']['test'])
    costs={}
    for r in agg['runs']:
        check(r['selected_step']==100,'choice')
        pars=r['parameters']
        costs[r['kind']]={k:pars[k] for k in ('active_parameters','allocated_parameters','dense_forward_macs_per_example')}
        for key,values in r['test'].items():series[r['kind']+'_'+key]=values
    out={}
    for name,r in series.items():
        d=r['per_digit']
        count=sum(v['valid_samples'] for v in d.values())
        check(count==r['valid_samples']==180493 and sum(v['utterances'] for v in d.values())==r['utterances']==64,'count')
        pooled=math.fsum(v['mse']*v['valid_samples'] for v in d.values())/count
        snr=10*math.log10(series['silence']['mse']/pooled)
        check(abs(r['mse']-pooled)<1e-12 and abs(r['snr_from_global_signal_and_error_db']-snr)<1e-8,'metric')
        out[name]=dict(mse=r['mse'],pooled=pooled,snr_db=snr,better_than_silence=pooled<series['silence']['mse'])
    moment=get('rust_moment_ndu/results/QUALIFICATION.json')
    check(len(moment['base_results'])==moment['base_cases']==256 and len(moment['derivative_results'])==moment['derivative_checks']==192,'shapes')
    maxima={}
    for key in ('root_error','mean_error','variance_error','implicit_residual','derivative_error'):
        arr=moment['derivative_results' if key=='derivative_error' else 'base_results']
        v=max(abs(i[key]) for i in arr)
        check(v==moment['maxima'][key],'extreme')
        maxima[key]=v
    return dict(start='c723cb5ca5a3332da5dcca52129198a59507875b',end=commits[-1][0],files=len(files),
                distinct_blobs=len({r['sha'] for r in files}),commits=len(commits),changed=dict(Counter(f['status'] for f in files)),
                recovered=[x['filename'] for x in files if 'residual_hcsn_replay' in x['filename']],
                speech=out,tests=64,valid_samples=180493,costs=costs,source_records=src['record_count'],
                moment_maxima=maxima,public_results_only=True,training_runs=0,actions=0)


if __name__=='__main__':print(json.dumps(review(Path(sys.argv[1])),indent=2))
