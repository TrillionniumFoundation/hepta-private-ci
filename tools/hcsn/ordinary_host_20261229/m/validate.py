"""Check public receipts, reference frames and numerical/driver identities."""
from pathlib import Path
from hashlib import sha256
import json,re,sys,subprocess

HERE=Path(__file__).resolve().parent
SIZES={'0.1B':(1024,24),'0.5B':(2048,30),'1B':(2560,38)}
Q=1<<24

def digest(b):
    return sha256(b).hexdigest()

def valid(s):
    assert isinstance(s,str) and re.fullmatch(r'[a-f0-9]{64}',s) and int(s,16)>0

def obj(name):
    return json.loads((HERE/name).read_bytes())

def raw(o):
    return json.dumps(o,separators=(',',':'),sort_keys=True,allow_nan=False).encode()

def check_record(r,size,meta):
    spec=meta['details']
    frozen=(HERE/(size+'.json')).read_bytes()
    frame=json.loads(frozen)
    width,layers=SIZES[size]
    count=2*(1+4*layers+7)
    params=33*width+(width+1)*(4*layers*width+28)
    assert spec['reference']==digest(frozen) and spec['size']==size==frame['size']
    assert r['physical']==spec and r['qualified'] is False
    assert r['source']==spec['rust']['base_rust']==obj('../l/K2.json')['candidate_tree']
    assert r['test_sha256']==spec['rust']['sha256']
    for k in ('peer','reference'):valid(spec[k])
    assert r['gate']==dict(exit=0,ready=True) and r['op']=='loopback'
    assert r['cli_sha256']==obj('../l/RUNS.json')['cases']['cli']['binary_sha256']
    b=r['build']
    assert b['cargo_exit']==b['exit']==0 and b['errors']==[] and b['built']==1
    assert b['target']=='int02_local_parity' and b['binary_bytes']>0
    valid(b['binary_sha256'])
    valid(b['build_log_sha256'])
    t=r['trial']
    assert r['exit']==t['actual_exit']==t['exit']==0
    assert t['exact_match'] is True and t['passed']==[spec['rust']['actor']]==['int02_hcsn_generations']
    assert all(t[k]==[] for k in ('num_lines','rust_lines','signals','test_lines'))
    valid(t['log_sha256'])
    n=t['numerical']
    assert n['numel']==params and n['bytes']==params*4 and n['tensors']==count and n['size']==size
    assert n['changed']==width+1 and n['init_ms']>0 and n['numpy']=='2.3.5'
    assert len(n['events'])==len(frame['rows'])==2
    pairs=[]
    prediction=[0]*8
    samples=[]
    shifts=[]
    for j,(e,a) in enumerate(zip(n['events'],frame['rows'],strict=True),1):
        assert e['generation']==j and e['used']==count
        assert all(type(e[k]) is int and e[k]>=0 for k in ('forward_us','seal_us','rss','peak'))
        assert e['forward_us']>0 and e['peak']>=e['rss']>=n['bytes']
        assert e['prompt']==digest(a['prompt'].encode()) and e['response']==digest(a['record'].encode())
        q=json.loads(a['prompt'][5:])
        y=json.loads(a['record'])
        assert b'HCSN '+raw(q)==a['prompt'].encode() and raw(y)==a['record'].encode()
        assert q['generation']==y['generation']==j and q['size']==y['size']==size and y['index']==1
        assert set(q)=={'generation','size','weights','heads','input_q24'}
        assert set(y)=={'generation','size','weights','heads','index','prediction_q24','scores_q24',
                        'before','after','hidden','state','alternate_q24'}
        assert len(q['input_q24'])==32 and all(type(z) is int and abs(z)<=Q for z in q['input_q24'])
        samples.append(q['input_q24'])
        for k in ('weights','heads','before','after','hidden','state'): valid(y[k])
        pair=(y['weights'],y['heads'])
        assert pair==(q['weights'],q['heads'])
        pairs.append(pair)
        assert y['prediction_q24']==prediction
        if j==2:assert y['before']==after
        after=y['after']
        scores=y['scores_q24']
        assert len(scores)==28 and all(type(z) is int and abs(z)<=8*Q for z in scores)
        prediction=[2*z-Q for z in scores[8:12]]+scores[4:8]
        assert scores[8]!=y['alternate_q24']
        shifts.append((1 if j==2 else -1)*(scores[8]-y['alternate_q24']))
    assert pairs[0][0]!=pairs[1][0] and pairs[0][1]!=pairs[1][1]
    assert frame['inputs_sha256']==digest(raw(samples))
    return dict(physical_parameters=params,bytes=params*4,full_forwards=2,tensors_each=count,
                changed=n['changed'],child_minus_parent_q24=shifts,
                init_ms=n['init_ms'],forward_us=sum(e['forward_us'] for e in n['events']),
                second_seal_us=n['events'][1]['seal_us'],peak=max(e['peak'] for e in n['events']))

def verify(r,jobs):
    if not __debug__:raise ValueError('requires assertions')
    assert set(r)==set(jobs)==set(SIZES)
    assert len({e['build']['binary_sha256'] for e in r.values()})==1
    assert len({e['test_sha256'] for e in r.values()})==1
    assert len({e['physical']['peer'] for e in r.values()})==3
    assert len({obj(s+'.json')['inputs_sha256'] for s in SIZES})==1
    v={size:check_record(r[size],size,jobs[size]) for size in SIZES}
    pipe=obj('PIPE.json')
    assert pipe['worker']==r['0.1B']['physical']['peer'] and not pipe['host'] and not pipe['real_receipt']
    assert pipe['valid_events']==2 and len(set(pipe['rejected']))==12
    return dict(models=v,computational_matches=6,physical_forwards=6,
                small_pipe_refusals=len(pipe['rejected']),ordinary_objective=False,
                operationally_independent=False,credit_or_reward=False,automatic_adoption=False)

def altered(cases,jobs):
    count=0
    for size in SIZES:
        for path,value in [
            ('qualified',True),('op','compile_only'),('source','0'*40),('gate.ready',False),
            ('build.binary_sha256','0'*64),('test_sha256','0'*64),('cli_sha256','0'*64),
            ('physical.peer','0'*64),('physical.reference','0'*64),
            ('trial.passed',[]),('trial.actual_exit',1),('trial.exact_match',False),
            ('trial.numerical.numel',0),('trial.numerical.changed',0),
            ('trial.numerical.events.0.prompt','0'*64),('trial.numerical.events.1.response','0'*64),
            ('trial.numerical.events.1.used',1),('trial.numerical.events.1.peak',0),
            ('trial.numerical.events.1.generation',1),
        ]:
            trial=json.loads(json.dumps(cases))
            o=trial[size]
            ks=path.split('.')
            for k in ks[:-1]:o=o[int(k) if k.isnumeric() else k]
            assert o[ks[-1]]!=value
            o[ks[-1]]=value
            try:verify(trial,jobs)
            except AssertionError:count+=1
            else:raise ValueError('accepted mutation '+size+':'+path)
    return count

def rebuild(roots,repo,assets):
    jobs={}
    for s in SIZES:
        cmd=[sys.executable,'-B',str(HERE/'driver.py'),*roots,repo,assets,s]
        jobs[s]=json.loads(subprocess.check_output(cmd))
    return jobs

if __name__=='__main__':
    if len(sys.argv)==9:
        print(json.dumps(rebuild(sys.argv[1:7],*sys.argv[7:]),sort_keys=True,indent=2))
    elif len(sys.argv)==1:
        cases=obj('RUNS.json')
        jobs=obj('JOBS.json')
        print(json.dumps(dict(verify(cases,jobs),altered_receipt_cases_refused=altered(cases,jobs)),
                         sort_keys=True,indent=2))
    else:raise SystemExit('validate.py [MAIN ROBUST RSI LATEST CURRENT LATER REPO ASSETS]')
