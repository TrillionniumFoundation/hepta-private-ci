"""Reproduce the pinned native kernel and compare with independently frozen attention."""
import hashlib,json,sys,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
PIN='296a325b4869b203f22df084768feb188ff417d81dbc458ba3284c5157cde4bd'
FIRST='a5f32a0e74d06c8c6abd3b0824c5c6353bb320a9'
def need(x,reason):
    if not x:
        raise ValueError(reason)
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def validate(main,compiler):
    listing=HERE/'bind_sources.tsv'
    need(digest(listing)==PIN,'sources')
    counts={'main':0,'hepta':0}
    for line in listing.read_text().splitlines():
        repo,ref,h,k=line.split('\t')
        root={'main':main,'hepta':compiler}[repo]
        p=root/k
        need(p.resolve().is_relative_to(root.resolve()) and digest(p)==h,k)
        counts[repo]+=1
    return counts
def build(main,compiler,folder):
    counts=validate(main,compiler)
    need(not folder.exists(),'fresh build only')
    sys.path.insert(0,str(main))
    from tools.hcsn.leased_stem_20261230.hia_kernel import compile_kernel
    r=compile_kernel(compiler,folder)
    need(r['source_sha256']==digest(main/'tools/hcsn/leased_stem_20261230/affine_step.hepta'),'assembly')
    details=r.pop('build')
    return dict(source_counts=counts,result=dict(r,binary=details['artifact_sha256'],metadata=sorted(details)))
def check(result):
    att=result['attend']
    need(att['n']==657 and att['coreMistakes']==0,'panel')
    a,b=result['numpy'],result['hia']
    for v in (a,b):
        u=v['result']
        need(u['input_sha256']==att['input'] and u['episodes']==att['n'] and
             u['actual_forward_calls']==att['frames'],'stream')
        need(not u['discrete_mismatch_indices'] and u['max_abs_margin_error']<1e-11,'reference')
        need(v['totals']==att['stem'],'scores')
    need(b['result']['actual_native_exports']==att['frames']*16,'calls')
    need(a['result']['actual_native_exports'] is None,'control')
    need(a['result']['weight_sha256']==b['result']['weight_sha256']==digest(HERE/'evidence_bind_weights.json'),'same weight')
    need(a['result']['core_id']!=b['result']['core_id'],'backend')
    need(att['counts']['binary']['ordered']==[512,512] and att['counts']['invalid']['ordered']==[0,112],'attention')
    need(att['stem']['prediction_counts']['stem']['raw_wrong_nonzero']==112,'scope')
    return dict(calls=b['result']['actual_native_exports'],frames=att['frames'],episodes=att['n'])
def run(main,work,folder):
    work.mkdir(exist_ok=False,parents=True)
    def node(*args):
        return subprocess.check_output(['node',*args],cwd=HERE)
    events=work/'future.jsonl'
    events.write_bytes(node('bind_holdout.cjs',FIRST))
    record=work/'trace.json'
    record.write_bytes(node('evidence_bind.cjs','--file',str(events),'--trace'))
    out=dict(attend=json.loads(node('bind_attend.cjs',str(events))))
    for name,args in [('numpy',[]),('hia',['--hia-build',folder])]:
        raw=subprocess.check_output([sys.executable,'-IB',HERE/'evidence_bind_physical.py',main,events,
             '--reference',record,*args])
        out[name]=dict(result=json.loads(raw),totals=json.loads(record.read_bytes())['totals'])
    check(out)
    return out
if __name__=='__main__':
    v=sys.argv[1]
    paths=[Path(x).resolve() for x in sys.argv[2:]]
    if v=='check':
        result=check(json.loads((HERE/'bind_fresh.json').read_bytes()))
    elif v=='build':
        result=build(*paths)
    elif v=='run':
        result=run(*paths)
    else:
        raise ValueError('build main compiler dest | run main tempdir build_dir | check')
    print(json.dumps(result,sort_keys=True))
