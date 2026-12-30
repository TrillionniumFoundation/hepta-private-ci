"""Public aggregate checks or private local replication from the pinned IOB2 files."""
import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path
from math import comb

ROOT=Path(__file__).resolve().parent
PUBLIC=tuple("""
DECISIONS.json DIAGNOSE.json LOCK.json PINS.json PROTOCOL_ZH.md README_ZH.md
RESULTS.json SAMPLES.json WEIGHT_INDEX.json
compact.py diagnose.py evaluate.py freeze.py prepare.py readout.py verify.py wires.py
public.py NOTICE_ZH.md
""".split())
def digest(raw):return hashlib.sha256(raw).hexdigest()
def data(name):return json.loads((ROOT/name).read_bytes())
def index():
    return {n:digest((ROOT/n).read_bytes()) for n in sorted(PUBLIC)}
def check():
    if not __debug__:raise RuntimeError('Enable Python assertions.')
    assert index()==data('MANIFEST.json')
    for n,h in data('LOCK.json').items():
        if n in PUBLIC:assert digest((ROOT/n).read_bytes())==h
    results=data('RESULTS.json')
    decisions=data('DECISIONS.json')
    draws=data('SAMPLES.json')
    diag=data('DIAGNOSE.json')
    for name,report in results.items():
        for scope in ('all','unique'):
            arms=report[scope]
            base=arms['frozen']
            assert arms['share']==arms['direct']
            assert arms['guard']==arms['guard_direct']
            for v in arms.values():
                assert v['old_lost']==0
                assert v['tp']==v['new_tp']+base['tp']
                assert v['fp']==v['new_fp']+base['fp']
                assert v['tp']+v['fn']==v['gold']==base['gold']
                assert v['answered']==v['tp']+v['fp']
                assert v['f1']==2*v['tp']/max(1,v['answered']+v['gold'])
                assert v['utility']==v['new_tp']-5*v['new_fp']
                assert v['exact_sent']==base['exact_sent']+v['sentences_fixed']-v['sentences_lost']
        main=report['all']['guard']
        assert main['n_sent']==decisions[name]['n']
        n=main['new_tp']+main['new_fp']
        assert n==decisions[name]['number']
        if not name.endswith('-test'):continue
        lang=name.split('-')[0]
        z=report['audit']
        idx=draws[lang]
        m=len(idx)
        assert idx==sorted(set(idx)) and m==n//2 and all(0<=i<n for i in idx)
        k=z['errors_seen']
        assert 0<=k<=m
        # Enumerate every compatible total instead of using the locked binary search.
        threshold=comb(n,m)
        def possible(total):
            return 40*sum(comb(total,u)*comb(n-total,m-u) for u in range(k+1))>threshold
        limit=max(f for f in range(k,n-m+k+1) if possible(f))-k
        held=n-m
        assert z['max_errors']==limit
        assert z['audited']==m and z['held']==held and z['original']==n
        assert z['min_correct']==held-limit and z['min_utility']==held-6*limit
        assert z['actual_errors']==main['new_fp']-k
        assert z['actual_correct']==held-z['actual_errors']
        assert z['actual_utility']==held-6*z['actual_errors']
        assert z['pass_gate']==(held-limit>=5 and 6*limit<held)
        assert sum(diag[lang]['errors'].values())==n and diag[lang]['errors']['LOC']==main['new_tp']
    print('Aggregate checks passed. No raw data or weights checked.')
def private_save(path,raw):
    if path.exists():
        assert path.read_bytes()==raw
        return False
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:
        f.write(raw)
    return True
def rebuild(source,keep):
    from prepare import main as project
    from freeze import train,prepare,pack
    from compact import encode,decode
    from evaluate import run
    from diagnose import diagnostics
    with tempfile.TemporaryDirectory(prefix='circuit-transfer-') as tmp:
        cache=Path(tmp)
        project(source,cache,'words')
        bank=train(cache)
        meta,blob=encode(bank)
        assert meta==data('WEIGHT_INDEX.json')
        assert decode(meta,blob)==bank
        assert prepare(cache,bank)==data('DECISIONS.json')
        project(source,cache,'tags')
        # The locked evaluator expects its canonical weights beside this script.
        w=ROOT/'WEIGHTS.json'
        raw=pack(bank)
        assert digest(raw)==meta['sha256']
        made=private_save(w,raw)
        try:
            outcome=run(cache)
            assert pack(outcome)==(ROOT/'RESULTS.json').read_bytes()
            diagnostics_by_language={k:diagnostics(cache,bank,k,outcome[k+'-test']) for k in bank}
            assert pack(diagnostics_by_language)==(ROOT/'DIAGNOSE.json').read_bytes()
            if keep:private_save(ROOT/'WEIGHTS.z.base64',blob)
        finally:
            if made and w.read_bytes()==raw:w.unlink()
    print('Verified source files, compiled weights, predictions, scores and diagnostics.')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',type=Path)
    parser.add_argument('--keep-local',action='store_true')
    args=parser.parse_args()
    if args.keep_local and args.source is None:parser.error('local export requires --source')
    check()
    if args.source is not None:rebuild(args.source,args.keep_local)
