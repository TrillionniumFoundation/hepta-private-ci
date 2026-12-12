"""Run offline replays in a fresh scratch directory using only files in RELEASE.txt."""
from pathlib import Path
import json,sys,math,tempfile,subprocess,shutil,hashlib,statistics

if not __debug__:raise RuntimeError('Assertions must be enabled')
root=Path(__file__).resolve().parent
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def compare(a,b,trace=''):
    if isinstance(a,dict):
        assert set(a)==set(b),trace
        for k,v in a.items():
            if k!='numpy':compare(v,b[k],trace+'/'+k)
    elif isinstance(a,list):
        assert len(a)==len(b),trace
        for i,(u,v) in enumerate(zip(a,b,strict=True)):compare(u,v,trace+'/'+str(i))
    elif type(a) is float:
        assert math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12),(trace,a,b)
    else:assert type(a)==type(b) and a==b,(trace,a,b)

def timing(old,new):
    before=read(old)
    after=read(new)
    for k in ('source','protocol','reference_q24_sha256'):
        assert before[k]==after[k]
    assert set(before['runs'])==set(after['runs'])
    for scope,batch in before['runs'].items():
        again=after['runs'][scope]
        for k in ('reg','targets','paired_orders'):compare(batch[k],again[k])
        assert set(batch['methods'])==set(again['methods'])
        for label,method in batch['methods'].items():
            for x in [method,again['methods'][label]]:
                assert len(x['times_ns'])==31 and min(x['times_ns'])>0
                assert abs(statistics.median(x['times_ns'])/1000-x['median_us'])<1e-9
            if 'checks' in method:
                for u,v in zip(method['checks'],again['methods'][label]['checks'],strict=True):
                    assert u['relative_grad']<=1e-8 and v['relative_grad']<=1e-8
                    for k in ('n','objective','train_differences','test_differences','eval_hits'):compare(u[k],v[k])
            else:
                for k in ('action_differences','utility_trajectory'):compare(method[k],again['methods'][label][k])
        if 'kkt' in batch['methods']:
            a=batch['methods']['kkt']['times_ns']
            b=batch['methods']['append']['times_ns']
            ratios=[x/y for x,y in zip(a,b,strict=True)]
            print(scope,'original paired KKT/append median',statistics.median(ratios),'wins',sum(z>1 for z in ratios))

def replay(dst):
    files=(root/'RELEASE.txt').read_text().splitlines()
    assert len(files)==len(set(files))
    assert all(k and not Path(k).is_absolute() and '..' not in Path(k).parts for k in files)
    checks=(root/'CHECKSUMS.sha256').read_text().splitlines()
    assert checks==[sha(root/k)+'  '+k for k in files if k!='CHECKSUMS.sha256']
    for k in files:
        path=dst/k
        path.parent.mkdir(exist_ok=True,parents=True)
        if path.suffix=='.py' or path.name in ('FREEZE.json','ROUTER_PUBLIC.json','hepta-execution-manifest.json','stdout.log') or path.suffix=='.xz' or path.name.endswith('_PROTOCOL.json'):
            shutil.copyfile(root/k,path)
    def run(directory,*args):
        subprocess.run([sys.executable,'-B',*args],cwd=directory,check=True,stdout=subprocess.DEVNULL)
    def compared(rel):
        compare(read(root/rel),read(dst/rel),str(rel))
    assert sha(root/'signed_legal_id_completion/FORMATTED.patch')==read(root/'signed_legal_id_completion/PORTABLE_RECEIPT.json')['formatted_patch_sha256']
    for p in [Path('.'),Path('confirm')]:
        if p==Path('confirm'):
            # Confirm was preregistered against the retained original byte stream.
            assert read(root/p/'PROTOCOL.json')['prior_score_sha256']==sha(root/'SCORES.json')
            shutil.copyfile(root/'SCORES.json',dst/'SCORES.json')
        run(dst/p,'make_panel.py')
        for k in ('PANEL.json','PROTOCOL.json'):
            assert sha(root/p/k)==sha(dst/p/k)
        run(dst/p,'score.py')
        compared(p/'BASELINES.json')
        run(dst,'portable.py',*(() if p==Path('.') else ('confirm',)))
        compared(p/'VERIFIED.json')
        run(dst/p,'score.py')
        compared(p/'SCORES.json')
        print(p,'panels, receipts, raw FP32, exact Q24, baselines and predictions checked')
    for script,report in [('anchors','ANCHORS'),('blocks','BLOCKS')]:
        run(dst,script+'.py')
        compared(report+'.json')
    for p in [Path('.'),Path('confirm')]:
        for script in ('repair','codebook','sparse'):
            run(dst,script+'.py',str(p))
            compared(p/(script.upper()+'.json'))
    run(dst/'confirm','diagnostic.py')
    compared('confirm/DIAGNOSTICS.json')
    print('overlap, diagnostic controls, finite certificates, label recovery and topology checked')
    for script in ('matched','kkt'):
        run(dst,script+'.py')
        k=script.upper()+'.json'
        timing(root/k,dst/k)
    print('linear solver trajectories checked with fresh timings. No model reruns or network operations.')

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='routing-offline-') as d:replay(Path(d))
