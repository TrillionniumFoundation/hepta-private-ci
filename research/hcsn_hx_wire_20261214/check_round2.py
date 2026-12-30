"""Offline checks. No installation, remote execution, uploads or model retraining."""
from pathlib import Path
from hashlib import sha256
import json,os,sys,subprocess,shlex
from argparse import ArgumentParser
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[k]="1"

def read(path):
    return json.loads(Path(path).read_text())

def run(folder,cmd):
    r=subprocess.run([sys.executable,"-B",*shlex.split(cmd)],cwd=folder,
                     capture_output=True,text=True)
    if r.returncode:
        raise RuntimeError((folder,cmd,r.stdout[-500:],r.stderr[-1400:]))
    return r.stdout

def verify_saved():
    sol=read("debt_put/verify.json")
    assert sol['old']['implied_C']<0
    for key in "AB":
        p=sol[key]
        assert 0<p['q']<1 and p['C']>0 and p['cashflow_contact']<0
        assert p['curvature'][0]>0>p['curvature'][1]
        assert p['errors']['density']<1.21e-15 and p['errors']['resolvent']<3.7e-15
    d=read('debt_spikes/chain.json')
    assert d['first_down']==[[15,15],[16,16],[17,18],[19,20],[21,21]]
    assert sum(d['returns'].values())==d['source_boxes']==800
    assert d['disconnect'][0]['last_possible_down_before']['5']==195
    for x in read('ephys/phase.json').values():
        a=x['tolerance_ms']['4']
        assert a['true']==19 and abs(a['F1']-2*a['hits']/(a['pred']+19))<1e-14
        assert x['prefix_error']<1e-8 and x['max_step']<1.5
    p=read('population/results.json')['scores']['hx']['cv']
    assert p['n_bins']==200 and p['observed']==19 and 21<p['expected_count']<21.1
    assert 37.7<p['nll_nats']<37.8
    assert read('language/stream.json')['test_tokens']==55680
    for name in ('put','two_hits'):
        lm=read('debt_lm/'+name+'.json')
        assert lm['test_tokens']==55680 and lm['hash']==read('language/colab.json')['hash']
    print('Analytic contract, propagation, electrophysiology and text invariants OK.',flush=True)

def verify_native():
    # The CI run predates the change to the exact-only reference branch.
    # Recreate the archived bytes in memory and check the recorded hash.
    src=Path("debt_put/arc.py").read_text()
    original="".join(v for v in src.splitlines(keepends=True) if not v.startswith(
        ("EXACT_REST=","    # The analytic and","    c0,p0=EXACT_REST ")))
    original=original.replace("R=.65*(r-p0)","R=.65*(r-P0)").replace(".8*(c-c0)",".8*(c-C0)")
    for tag,ext,ed in [('rust','rs','rs'),('cpp','cpp','hpp')]:
        j=read('rust_debt/'+tag+'.json')
        if tag=='rust':
            assert len(j['tests'])==6 and all(r.endswith(' ok') for r in j['tests'])
        for field,file in [('source','arc.'+ext),('script','compare.py'),('edit','edit.'+ed),('editing_script','editing.py')]:
            assert sha256((Path('rust_debt')/file).read_bytes()).hexdigest()==j[field+'_sha256']
        assert sha256(original.encode()).hexdigest()==j['reference_sha256']
        assert j['fit']['steps']==300 and j['fit']['max_parameter_difference']<4e-15
        assert j['edit']['accepted'] and j['edit']['restore_bitwise'] and len(j['edit']['rejected'])==3
        for task,n in [('audio',1440),('digits',360)]:
            v=j['fit']['holdout'][task]
            assert v['count']==n and v['disagree']==0 and j['edit'][task]['flips']==0
            assert v['actual_down']==v['expected_down']
    print("Native trainer artifact identities, predictions and rollback OK.",flush=True)

def verify_cloud():
    for row in read("cloud_runs.json"):
        path=Path(row['result'])
        payload=run(path.parent,row['pack'])
        assert row['request']=='hx-wire-colab-'+row['source_sha256'][:12]
        assert sha256(payload.encode()).hexdigest()==row['source_sha256'], row['pack']
        assert sha256(path.read_bytes()).hexdigest()==row['result_sha256'], path
        result=read(path)
        assert not set(result).intersection(('error','failure'))
        assert "T4" in result['device']
        if row.get('report'):
            text=run(path.parent,row['report'])
            assert text==path.with_name(row['markdown']).read_text(), path
    assert run('language','gpu_report.py')==Path('language/GPU_TABLES.md').read_text()
    print("Collected T4 script and data hashes and generated tables OK.",flush=True)

def main():
    if not __debug__:raise RuntimeError("Run with Python assertions enabled")
    ap=ArgumentParser()
    ap.add_argument('--proofs',action='store_true',help='also repeat interval and stochastic checks')
    args=ap.parse_args()
    verify_saved()
    verify_native()
    verify_cloud()
    for folder,cmd,file in [('debt_put','verify.py','verify'),('debt_put','arc.py','arc_verify'),
                             ('debt_put','summary.py','summary')]:
        assert json.loads(run(folder,cmd))==read(folder+'/'+file+'.json'),cmd
    for folder,cmd in [('lifelong','check.py'),('curvature','check.py'),('vision_cpu','verify.py'),
                       ('paired_cpu','check.py'),('vision_debt','verify.py'),('.','-m video_debt.verify'),
                       ('.','-m native_hia2.verify'),('.','-m hia_debt.verify'),('power','test_bounds.py'),
                       ('paired_image','test_protocol.py')]:
        run(folder,cmd)
        print(folder,cmd,"OK",flush=True)
    if args.proofs:
        for mod,func in [('continuous',"{s:safe.certify(safe.Contract(s)) for s in ['A','B']}"),
                         ('sampled','safe.prove()'),('chain','safe.verify()')]:
            code=f"import json, {mod} as safe; print(json.dumps({func}))"
            assert json.loads(run('debt_spikes',"-c "+shlex.quote(code)).splitlines()[-1])==read('debt_spikes/'+mod+'.json')
            print(mod,"interval propagation OK",flush=True)
        for name in ('feedback2','feedback3','feedback4'):
            assert json.loads(run(name,'verify.py'))==read(name+'/results.json')
            print(name,"reconstructed",flush=True)
    print('Second-round offline checks passed.')

if __name__=="__main__":
    main()
