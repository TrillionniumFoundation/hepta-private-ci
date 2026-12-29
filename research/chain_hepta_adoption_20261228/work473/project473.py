"""Optional numeric projection. Only requires the two local reviewed checkout directories."""
from pathlib import Path
import base64,hashlib,json,math,sys,zlib
BASE='research/ndu_portfolio_continuation_20261229/rust_moment_ndu/'
MANIFEST='21c9109553e5a48dedc04103518734edeb17185947b6952fc1b875163b6522ce'
FREEZE='bd6452dbe8b3b3494951b54d0e4c9f04dc09bbc7359ffdd39fbdf13d7c76696b'

def sha(raw):return hashlib.sha256(raw).hexdigest()
def need(ok,key):
    if not ok:raise ValueError(key)
def encode(d):
    raw=json.dumps(d,separators=(',',':'),allow_nan=False).encode()
    return base64.b64encode(zlib.compress(raw,9)).decode()

def project(root):
    root=Path(root)
    idx=(root/'index.json').read_bytes()
    lookup={row['path']:row for row in json.loads(idx)}
    hashes={}
    def blob(path,b):
        g=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
        need((lookup[path]['size'],lookup[path]['sha'])==(len(b),g),'blob')
        hashes[path]=g
    raw=(root/BASE/'PUBLICATION_MANIFEST.json').read_bytes()
    need(sha(raw)==MANIFEST,'manifest')
    blob(BASE+'PUBLICATION_MANIFEST.json',raw)
    m=json.loads(raw)
    files={r['path']:r for r in m['files']}
    checked={}
    def read(p):
        need(p.startswith(BASE)or p.startswith('codex-rs/hepta-bellman-operator/'),'scope')
        x=(root/p).read_bytes()
        need((len(x),sha(x))==(files[p]['bytes'],files[p]['sha256']),'upstream pin '+p)
        blob(p,x)
        checked[p]=sha(x)
        return x
    def data(name):return json.loads(read(BASE+name))
    fr=data('SOURCE_FREEZE_V2.json')
    need(checked[BASE+'SOURCE_FREEZE_V2.json']==m['source_freeze_sha256']==FREEZE,'freeze')
    for p,z in fr['files'].items():
        x=read(p)
        need((len(x),sha(x),len(x.splitlines()))==(z['bytes'],z['sha256'],z['lines']),'frozen inputs')
    es=data('EXECUTION_SUMMARY.json')
    need(es['base']==m['base_commit']==fr['base_commit'] and es['source_freeze']['sha256']==FREEZE,'base')
    need(es['tests']=={'run':71,'passed':71,'skipped':0} and es['test_entry_failure_retained'] and
         es['first_attempt_ran_scientific_tests']is False and es['tests_repeated_after_fix']is False and
         es['just_fix_source_changed']is False,'upstream history')
    ins=data('results/INPUTS.json')
    out=data('results/QUALIFICATION.json')
    need(all(out[k]==v for k,v in es['qualification'].items()),'qualification')
    need(out['passed'] and out['training_steps']==0 and out['all_roundoff_error_bound']is None,'scope')
    need(es['retained_original_inputs']['sha256']==checked[BASE+'results/INPUTS.json'],'source')
    need(es['retained_binary_receipt']['sha256']==out['executable_sha256'],'binary reference')
    rows=[]
    for i,line in enumerate(read(BASE+'results/RUST_OUTPUT.tsv').decode().splitlines()):
        z=line.split('\t')
        need(len(z)==8 and int(z[0])==i,'probe ordering')
        rows.append([*map(float,z[1:6]),int(z[6]),int(z[7])])
    need(len(rows)==len(ins['queries'])==832 and len(ins['cases'])==256 and len(ins['checks'])==192,'denominators')
    cases=[]
    for i,r in enumerate(ins['cases']):
        need((r['profile_id'],r['law_id'])==divmod(i,32),'case ids')
        cases.append([r['counts'],r['values'],r['reward']])
    profiles=[x['parameters']for x in ins['cases'][::32]]
    refs=[]
    for i,r in enumerate(out['base_results']):
        e=r['reference']
        num=rows[i]
        vals=[e[k]for k in ('value','mean','variance')]
        need(r['base_id']==i and e['converged'] and r['rust_value']==num[0] and
             r['implicit_residual']==num[3],'reference')
        for j,k in enumerate(('root_error','mean_error','variance_error')):
            need(abs(num[j]-vals[j])==r[k],'base difference')
        refs.append(vals+[e['derivative'][0]])
    for c,d in zip(ins['checks'],out['derivative_results']):
        i=c['base_id']
        u,l,h=c['query_ids']
        need(all(d[k]==v for k,v in c.items())and c['atom']==0,'perturbation')
        y=rows[u][0]-rows[i][0]
        a,b,g=ins['cases'][i]['parameters'][:3]
        fd=(rows[h][0]-rows[l][0])/(2*c['epsilon'])
        need(y==d['monotonicity_margin'] and 1/(1+a*(b-g))*c['uplift']-y==d['contraction_slack'],'translation')
        need(fd==d['finite_difference'] and refs[i][3]==d['analytic_derivative'] and
             abs(fd-refs[i][3])==d['derivative_error'],'gradient')
    need(len(refs)==256 and len(out['derivative_results'])==192,'qualification counts')
    return dict(schema='P473-v1',manifest=MANIFEST,head='0cf0e50c5e23de71cc0afc6edaeb5d83e33ec47d',local_index=sha(idx),git_blobs=hashes,base=fr['base_commit'],files=checked,
                direct_frozen_files=len(fr['files']),dependency_pins_only=len(fr['dependencies']),
                upstream_tests=es['tests'],upstream_maxima=out['maxima'],upstream_executable=out['executable_sha256'],
                all_roundoff_error_bound=out['all_roundoff_error_bound'],profiles=profiles,
                laws_b64=encode(cases),observations_b64=encode(rows),scipy_b64=encode(refs))

if __name__=='__main__':
    s=json.dumps(project(sys.argv[1]),sort_keys=True,separators=(',',':'))
    need(len(s)<95000,'size')
    print(s)
