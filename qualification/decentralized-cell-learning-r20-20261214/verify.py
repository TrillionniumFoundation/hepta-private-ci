"""Read-only R20 archive checks. Optional local paths activate external replay."""
from pathlib import Path
import argparse, hashlib, subprocess, sys, re, json, os, csv, tempfile
from collections import Counter

ROOT=Path(__file__).resolve().parent
R17=ROOT.parent/'decentralized-cell-learning-r17-20261214'
R19=ROOT.parent/'decentralized-cell-learning-r19-20261214'
if not __debug__:raise RuntimeError('run with assertions')
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[name]='1'

def read(name):
    return json.loads((ROOT/name).read_bytes())

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def execute(folder,*args):
    job=[sys.executable,'-B',*map(str,args)]
    b=subprocess.check_output(job,cwd=ROOT/folder)
    print('ok',folder,str(args[0]),flush=True)
    return b

def integrity():
    for path in ROOT.rglob('*.py'):
        compile(path.read_bytes(),str(path),'exec')
    for path in ROOT.rglob('*.json'):
        json.loads(path.read_bytes())
    for path in ROOT.rglob('*.md'):
        for link in re.findall(r'\]\(([^ )<>\n]+)\)',path.read_text()):
            if link.startswith(('http:','https:','#','mailto:')):continue
            assert (path.parent/link.split('#')[0]).exists(),(path,link)
    for index in ROOT.rglob('SHA256SUMS'):
        for line in index.read_text().splitlines():
            h,path=line.split(maxsplit=1)
            assert digest(index.parent/path.lstrip('*'))==h,path
    for index in ROOT.rglob('PUBLISH_MANIFEST.json'):
        files=read(index)['files']
        if isinstance(files,list):
            assert len(files)==read(index)['file_count']
            assert sum(row['size'] for row in files)==read(index)['total_bytes']
            files={v['path']:dict(bytes=v['size'],sha256=v['sha256']) for v in files}
        for name,info in files.items():
            f=index.parent/name
            assert digest(f)==info['sha256'] and f.stat().st_size==info['bytes'],f
    u=read('audit/union.json')
    for name in ('chain','hepta'):
        row=read('audit/'+name+'_all.json')
        assert all(row[k]==v for k,v in u[name].items())
        assert row['manifest']==digest(ROOT/'audit/updated'/(name+'_tips.csv'))
        assert row['objects_read']==row['blobs']==sum(row['counts'].values())
        assert row['unique_bytes']==sum(row['sizes'].values())
    for k in ('objects_read','unique_bytes'):
        assert u['union'][k]==u['hepta'][k]+u['chain'][k]-u['overlap'][k]
    assert execute('audit','obligations.py')==(ROOT/'audit/obligations.csv').read_bytes()
    print('ok files, local links, frozen inventories and original scope')

def contracts(args):
    m=read('telecom/evidence/deployed.json')
    e=read('transfer/export.json')
    assert m['binary']==e['common_HIA']==read('intent/native/native.json')['device_sha256']
    assert m['check']==e['common_check'] and m['check']['differences']==0
    assert m['check']['exhaustive']==2**21 and len(e['recovered'])==6
    for name,d in m['splits'].items():
        assert d['clean']==d['success']==(25 if name.startswith('test/') else 2157)
    assert json.loads(execute('telecom','wire.py'))==read('telecom/evidence/wire.json')
    execute('telecom','-c',"""import json, pathlib, consensus, intersect, deploy, sieve
p=pathlib.Path('evidence')
assert sieve.oracle_check()==944 and consensus.tests()==88 and intersect.test()==528
r=json.loads((p/'consensus.json').read_bytes())
v=json.loads((p/'intersect.json').read_bytes())
assert all(a['head']==v['panels'][k]['sha'] for k,a in r['panels'].items())
profile,source=deploy.build(r['full'])
assert profile==json.loads((p/'merged.json').read_bytes())
assert source==(p/'merged.hia').read_bytes()
""")
    a=read('frontier/account.json')
    assert [a[k]['all_correct'] for k in ('teacher','protected','free')]==[20890,20900,20910]
    c=read('views/words.json')['metrics']['all']
    assert [c[k]['hit'] for k in ('wsp','joint_now','average_now')]==[10607,11298,11190]
    assert c['joint_now']['false_fire']-c['average_now']['false_fire']==209
    for folder,cmd in [('stream','check_archive.py'),('graph','verify_text.py'),('value','verify.py'),
        ('shared','verify.py'),('views','audit.py'),('scan','check_archive.py'),('scan','test_numeric.py'),
        ('frontier','check_archive.py'),('frontier','test_separate.py'),('slots','test_slots.py'),
        ('slots','check_archive.py'),('tariff','audit.py'),('growth','check.py'),('gates','test_gates.py')]:
        execute(folder,cmd)
    execute('select','test.py')
    assert json.loads(execute('select','audit.py'))==read('select/results.json')
    execute('drift','check.py')
    execute('referral','check.py')
    execute('lazy','check.py')
    execute('v2bound','check.py')
    execute('portfolio','test.py')
    assert json.loads(execute('portfolio','cross.py'))==read('portfolio/cross.json')
    execute('deadline','check.py',*(['--replay'] if args.deep else []))
    if args.deep:
        assert json.loads(execute('power','stream.py'))==read('power/stream.json')
    execute('privacy','check.py',*(['--replay'] if args.deep else []))
    execute('channel','test.py')
    assert json.loads(execute('channel','review.py'))==read('channel/review.json')
    assert sum(t['paths'] for t in read('channel/composed.json')['paired'].values())==18280
    for folder in ('arguments','arrays','argsreview'):
        for cmd in ('test.py','check.py'):execute(folder,cmd)
    assert json.loads(execute('drift','value.py'))==read('drift/value.json')
    assert read('sequence/stop.json')['conditional_bounds'][0][1]==10961
    assert read('port/results.json')['totals']['provable_on_sample']==15607
    for cmd in ('check','test_split'):execute('split',cmd+'.py')
    for cmd in ('memory','online'):
        assert json.loads(execute('split',cmd+'.py'))==read('split/'+cmd+'.json')
    for cmd in ('check_archive','test_losses','test_adam','test_online','test_threshold'):
        execute('match',cmd+'.py')
    execute('match','report.py','--verify')
    for cmd,name in [('experiment','results'),('recover','recovery')]:
        assert json.loads(execute('quorum',cmd+'.py'))==read('quorum/'+name+'.json')
    assert json.loads(execute('host','test.py'))==read('host/results.json')
    s=read('sequence/results.json')
    seq=s['methods']['joint/first']
    assert s['checks']==3*s['rows']==46821 and seq['exact_first']==11298
    assert s['unseen']==1165 and s['multiple']==4243
    assert read('sequence/stop.json')['methods']['single']['sha']==seq['sha']
    assert read('sequence/recurrent.json')['previous']['tools']==32152
    execute('port','-c','import channel,port;channel.tests();port.check()')
    for cmd in ['analysis.py','ledger.py']:execute('gates',cmd,'--verify')
    assert json.loads(execute('intent','review.py'))==read('intent/evidence/review.json')
    assert read('organization/results.json')['design_sha256']==digest(ROOT/'organization/design.md')
    with (ROOT/'organization/folds.csv').open() as f:
        assert Counter(r['root'] for r in csv.DictReader(f))=={'47':100}
    metrics=Counter()
    for name in ('fuse','fuse_extra'):
        for data in read('intent/native/'+name+'.json').values():
            metrics.update({k:v for k,v in data.items() if k!='sha256'})
    assert metrics['trials']==18280 and metrics['retired_reads']==237640

def validate(args,temp):
    integrity()
    execute('overlap','check.py',*([args.tau] if args.tau else []))
    contracts(args)
    execute('teaching','audit.py',*(['--deep'] if args.deep else []))
    execute('bounds','learning_review.py','--telecom',ROOT/'telecom','--output',temp/'review.json')
    assert read(temp/'review.json')==read('bounds/LEARNING_REVIEW.json')
    if args.deep:
        assert json.loads(execute('winner','winner.py'))==read('winner/results.json')
        assert json.loads(execute('organization','partition.py'))==read('organization/partition.json')
    if args.chain:
        if args.deep:
            assert json.loads(execute('v2bound','evaluate.py',args.chain))==read('v2bound/bounds.json')
            assert json.loads(execute('power','optimal.py',args.chain))==read('power/results.json')
        flags=['--r17',R17,'--r19',R19,'--chain',args.chain]
        execute('expansion','analyze.py','--root',ROOT,'--chain',args.chain)
        execute('credit','credit.py','--root',ROOT,'--chain',args.chain)
        execute('ledger','portable.py','verify',*flags,'--result',ROOT/'ledger/portable_results')
        execute('activation','verify.py',*flags,'--ledger',ROOT/'ledger','--telecom',ROOT/'telecom',
                '--result',ROOT/'activation/results')
    execute('capacity','check.py',*([args.run] if args.run else []))
    execute('dual','check.py',*([args.run] if args.run else []))
    if args.deep and args.run and args.hepta and args.tau:
        assert json.loads(execute('capacity','replay.py',args.run,args.tau,args.hepta))==read('capacity/replay.json')
        assert json.loads(execute('dual','factor.py',args.run,args.tau))==read('dual/factor.json')
        for variant,file in [('purge','purge_replay'),('packed','replay')]:
            assert json.loads(execute('dual','replay.py',args.run,args.tau,args.hepta,variant))==read('dual/'+file+'.json')
    if args.run:
        execute('transfer','rebuild.py',args.run,'--out',temp/'reconstructed')
        saved=temp/'reconstructed/compact'
        execute('radius','radius.py',args.run,saved)
        if args.hepta:
            execute('transfer','export.py',args.run,saved,temp/'export.json',args.hepta)
            assert read(temp/'export.json')==read('transfer/export.json')
    if args.tau:
        assert json.loads(execute('.','inputs.py',args.tau))['count']==28
        if args.deep:
            assert json.loads(execute('dual','panels.py',args.tau))==read('dual/panels.json')
            execute('credit','panel.py','--root',ROOT,'--tau',args.tau)
            live=json.loads(execute('teaching','online.py',args.tau))
            frozen=read('teaching/online.json')
            for r in (live,frozen):
                del r['header_ns']
                for z in r['orders'].values():
                    for t in ('eval_ns','reduce_ns'):del z['costs'][t]
            assert live==frozen
            fast=json.loads(execute('teaching','fast.py',args.tau))
            original=read('teaching/fast.json')
            for k in ('controls','independent_decisions','packed'):assert fast[k]==original[k]
            for seed in original['orders']:
                for metric in ('checked','skipped'):
                    assert fast['orders'][seed]['filter'][metric]==original['orders'][seed]['filter'][metric]
        execute('use','verify.py',ROOT/'use/final_results','--tau',args.tau,'--intent',ROOT/'intent',
                '--telecom',ROOT/'telecom')
    if args.tau and args.hepta:
        if args.deep:
            assert json.loads(execute('referral','evaluate.py',args.tau,args.hepta))==read('referral/results.json')
            assert json.loads(execute('referral','fuse.py',args.tau,args.hepta))==read('referral/fusion.json')
            execute('expansion','specialize.py','--root',ROOT,'--tau',args.tau,'--hepta',args.hepta)
            for cmd,name in [('test','results'),('live','live')]:
                assert json.loads(execute('replication',cmd+'.py',args.tau,args.hepta))==read('replication/'+name+'.json')
            assert json.loads(execute('host','device.py',args.tau,args.hepta))==read('host/merge.json')
        execute('intent','edge.py',args.tau,args.hepta,temp/'edge')
        for item in ('native.json','decoder.hia','sender.json'):
            assert (temp/'edge'/item).read_bytes()==(ROOT/'intent/native'/item).read_bytes()
    if args.experiments:
        if not args.tau or not args.hepta:raise ValueError('--experiments requires --tau and --hepta')
        # Independent jobs, each with its own Python interpreter and temporary directory.
        from concurrent.futures import ThreadPoolExecutor
        def rerun(spec):
            folder,cmd,name,paths=spec
            assert json.loads(execute(folder,cmd+'.py',*paths))==read(folder+'/'+name+'.json')
        jobs=[('sequence',cmd,name,[args.tau])for cmd,name in
              [('train','results'),('recurrent','recurrent'),('stop','stop')]]
        jobs.extend(('arguments',cmd,name,[args.tau]) for cmd,name in
                    [('guard','guard'),('experiment','results'),('literal','literal')])
        jobs.append(('port','port','results',[args.tau,args.hepta]))
        jobs.extend(('channel',cmd,name,[args.tau,args.hepta]) for cmd,name in
                    [('trees','results'),('balance','balanced'),('choose','chosen'),('compose','composed')])
        jobs.extend(('arrays',cmd,name,[args.tau]) for cmd,name in
                    [('run','results'),('sets','sets')])
        # Keep memory-heavy sequence fits from crowding out fresh retraining.
        workers=max(1,min(4,int(os.environ.get('R20_WORKERS','2'))))
        with ThreadPoolExecutor(max_workers=workers) as pool:list(pool.map(rerun,jobs))
    if args.inventory:
        assert json.loads(execute('audit','union.py',args.inventory))==read('audit/union.json')
    if args.archive:
        execute('scan','scan_model.py','--archive',args.archive,'--verify')
    print('PASS',json.dumps({k:bool(v) for k,v in vars(args).items()},sort_keys=True))

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--deep',action='store_true')
    cli.add_argument('--experiments',action='store_true')
    for key in ('chain','run','hepta','tau','inventory','archive'):
        cli.add_argument('--'+key,type=lambda x:Path(x).resolve(strict=True))
    with tempfile.TemporaryDirectory() as work:
        validate(cli.parse_args(),Path(work))
