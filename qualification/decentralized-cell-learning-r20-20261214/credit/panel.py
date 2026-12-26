"""Restore exact use receipts and pair other policies with the same registered inputs."""
from collections import Counter
from contextlib import closing
from pathlib import Path
import argparse, base64, hashlib, importlib.util, json, lzma, os, sqlite3, sys, tempfile
if not __debug__:
    raise RuntimeError('assertions required')
for var in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[var]='1'
D = Path(__file__).resolve().parent
ARMS = ('language','wire','truth','constant5','ridge')
MODES = ('original','joint')
SHAPE = ('clean','writes','extra','reads','tickets')

def canonical(z):
    return json.dumps(z,sort_keys=True,separators=(',',':'),allow_nan=False)
def sha(x):
    return hashlib.sha256(x).hexdigest()
def read(p):
    return json.loads(p.read_bytes())
def pins(root):
    deps = ['use/final_results/'+n+'.json' for n in ('main_db','panel','bundle','report','FROZEN')]
    deps += ['use/'+n+'.py' for n in ('account','replay','verify')]
    deps += ['intent/'+n for n in ('controls.py','intent.py','evidence/calibrated.json',
        'evidence/results.json','evidence/weights.json','evidence/bottleneck.json',
        'evidence/table.json','native/sender.json','native/native.json')]
    deps += ['bounds/CARDINALITY.json','bounds/final_results/result.json']
    deps += sorted(str(p.relative_to(root)) for p in (root/'telecom').glob('*.py'))
    deps += ['telecom/manifest.json']
    return {str(k):sha((root/k).read_bytes()) for k in deps}

def restore(root):
    u = root/'use'
    sys.path.insert(0,str(u))
    spec=importlib.util.spec_from_file_location('use_verifier',u/'verify.py')
    uv=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(uv)
    inputs=u/'final_results'
    packed=read(inputs/'main_db.json')
    packed_bytes=base64.b64decode(packed['data'],validate=True)
    assert sha(packed_bytes)==packed['compressed_sha256']
    db_bytes=lzma.decompress(packed_bytes)
    assert sha(db_bytes)==packed['sha256'] and len(db_bytes)==packed['size']
    saved=read(inputs/'panel.json')
    registry=uv.expected_registry(saved)
    bundle=read(inputs/'bundle.json')
    assert canonical(bundle['terminal'])==canonical(read(root/'intent/evidence/table.json'))
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'main.sqlite'
        path.write_bytes(db_bytes)
        audit=uv.audit(path,registry,uv.Model(bundle))
        assert audit['head']==read(inputs/'report.json')['main_audit']['head']
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
            claims={k:json.loads(body) for k,body in db.execute('SELECT purpose,body FROM consumed')}
            attempts=Counter()
            for purpose,lo,hi,status in db.execute('SELECT purpose,cost_lo,cost_hi,status FROM attempt'):
                if status=='external_pending':
                    assert lo is None and hi is None
                    continue
                assert status in ('committed','replay') and lo==hi=='1/1000000'
                attempts[purpose]+=1
    assert len(registry)==len(claims)==len(attempts)==1280
    assert set(registry)==set(claims)==set(attempts)
    assert Counter(attempts.values())=={1:1279,65:1}
    assert len(audit['unbounded_cost_tickets'])==1 and audit['attempts']==1345
    return saved,registry,claims,attempts,audit

def rebuild(root,tau):
    before=pins(root)
    saved,reg,claims,attempts,audit=restore(root)
    from replay import vector, encode, simulations, first
    sys.path.insert(0,str(root/'intent'))
    from intent import Suite, GOALS, predict, M, np
    from controls import sensors
    suite=Suite(tau)
    tr,te=(suite.groups[k] for k in ('train','test'))
    assert te==saved['task_ids']
    paths=sorted(k for k in M if '/results/' in k)
    assert len(paths)==4
    panel={(r['source'],r['simulation_id']):r for r in saved['rows']}
    seen=set()
    train=[]
    counter=Counter()
    for j,k in enumerate(paths):
        assert sha((tau/k).read_bytes())==saved['source_sha256'][j]==M[k]
        for row in simulations(tau/k):
            sid,task=row['id'],row['task_id']
            assert sid not in seen
            seen.add(sid)
            counter[(j,task)]+=1
            text=first(row['messages'])
            assert text
            x=encode(text)
            if task in tr:
                train.append((x,GOALS.index(suite.goal(task))))
            else:
                item=panel.pop((j,sid))
                assert item['task_index']==te.index(task) and item['input_hex']==x
                assert item['utterance_sha256']==sha(text.encode())
    assert len(seen)==1824 and not panel and len(train)==1184
    assert counter==Counter({(j,t):4 for j in range(4) for t in tr+te})
    held={r['input_hex'] for r in saved['rows']}
    kept=[(x,y) for x,y in train if x not in held]
    assert len(kept)==200
    def ridge(data,lam):
        x=np.array([vector(t)+[1] for t,y in data],dtype=np.float64)
        labels=np.array([y for t,y in data])
        y=np.column_stack([np.eye(3)[labels//2],np.eye(2)[labels%2]])
        return np.rint(np.linalg.solve(x.T@x+lam*np.eye(x.shape[1]),x.T@y)*2**24).astype('<i4')
    cal=read(root/'intent/evidence/calibrated.json')['purged']
    raw=read(root/'intent/evidence/results.json')['arms']
    native=read(root/'intent/native/native.json')
    book=[0,1,0,2,3,3]
    assert cal['language']['settings']==0.5 and cal['wire']['settings']==dict(model=[1,32],partition=book)
    for name in ('language','wire'):
        opt=cal[name]['by_training_option']
        assert len(opt)==32
        assert max(range(32),key=lambda i:(opt[i][1],-opt[i][3],-opt[i][2]))==cal[name]['pick']
    source=ridge(train,32)
    language=ridge(kept,0.5)
    sender=ridge(kept,32)
    assert source.tolist()==read(root/'intent/evidence/weights.json')
    assert sender.tolist()==read(root/'intent/native/sender.json')
    assert sha(sender.tobytes())==native['sender_sha256']
    detector=np.array(read(root/'intent/evidence/bottleneck.json')['purged']['device_q24'],dtype=np.int64)
    observations=np.array([[sensors(suite,k,j) for k in te] for j in range(2)],dtype=np.int64)
    device=observations@detector
    labels=[GOALS.index(suite.goal(t)) for t in te]
    outcomes=read(root/'intent/evidence/table.json')
    tasks=[[Counter() for _ in MODES] for _ in te]
    total={(a,m):Counter() for a in ARMS for m in MODES}
    ordered=sorted(reg)
    bits=np.array([vector(reg[p]['input_hex'])+[1] for p in ordered],dtype=np.int64)
    a,b,c=map(lambda w:predict(bits,w).tolist(),(language,sender,source))
    checks=[]
    for n,p in enumerate(ordered):
        desc=reg[p]
        i=desc['task_index']
        mode=desc['mode']
        m=MODES.index(mode)
        z=device[m,i]
        pred=max((v for v in range(6) if book[v]==book[b[n]]),key=lambda v:z[v//2]+z[3+v%2])
        msgs=(a[n],pred,labels[i],5,c[n])
        assert claims[p]['message']==msgs[-1] and claims[p]['mode']==mode
        assert claims[p]['terminal']['metrics']==outcomes[i][m][msgs[-1]]
        checks.append([p,mode,i,msgs])
        row=[]
        for name,msg in zip(ARMS,msgs,strict=True):
            ok,clean,writes,extra,reads=outcomes[i][m][msg]
            total[name,mode].update(success=ok,clean=clean,writes=writes,extra=extra,
                reads=reads,both=int(msg==labels[i]))
            row.append((clean,writes,extra,reads+13*int(name=='wire'),attempts[p] if name=='ridge' else 0))
        tasks[i][m][tuple(row)]+=1
    bound=read(root/'bounds/CARDINALITY.json')
    assert bound['sources']['bound_result']==before['bounds/final_results/result.json']
    allowed=bound['panels']['test']['covered']
    assert allowed==25
    summaries={}
    for k in ARMS:
        summaries[k]={}
        for m,mode in enumerate(MODES):
            clean=[sum(v[tidx][0]*n for v,n in task[m].items()) for task in tasks for tidx in [ARMS.index(k)]]
            sums=total[k,mode]
            if k in ('language','wire'):
                expected=cal[k]['test'][mode]
                assert clean==expected['by_task'] and sums['reads']==expected['device_reads']
                assert sums['both']==expected['both']
                if k=='wire':
                    assert all(native['receiver_forward'][mode][k]==v for k,v in expected.items())
                    assert native['receiver_forward'][mode]['additional_reads']==13*640
            else:
                expected=raw[k][mode]
                assert clean==expected['clean_by_task'] and sums['reads']==expected['reads']
            assert all(sums[q]==expected[q] for q in ('success','clean','writes','extra'))
            summaries[k][mode]=dict(sums,additional_reads=13*640*int(k=='wire'))
    assert all(sum(hist.values())==16 for task in tasks for hist in task)
    assert all(max(r[m][j][1] for j in range(6))==r[m][lbl][1] for m in range(2)
               for r,lbl in zip(outcomes,labels,strict=True))
    assert all(r[0][lbl][1]==r[1][lbl][1] for r,lbl in zip(outcomes,labels,strict=True))
    assert sum(r[0][lbl][1] for r,lbl in zip(outcomes,labels,strict=True))==allowed
    # Carry the fixed-action impossibility premise through the joint intervention.
    from shift import SETS, inject
    from world import project
    categories=Counter()
    for i,k in enumerate(te):
        q=suite.tasks[k]['evaluation_criteria']
        if q['reward_basis']!=['ENV_ASSERTION']:
            assert any(a['name']=='transfer_to_human_agents' for a in q['actions'])
            categories['transfer']+=1
            possible=0
        elif any(project(a['name'],a['arguments']) is None for a in q['actions']):
            assert any(a['func_name']=='assert_no_overdue_bill' and a['assert_value'] is True and
                       a['arguments']=={'overdue_bill_id':'B1234321'} for a in q['env_assertions'])
            for indices in ((),SETS[suite.goal(k)[0]]):
                env=inject(suite,k,indices)
                assert env.tools.assert_no_overdue_bill('B1234321') is False
                assert str(env.tools._get_bill_by_id('B1234321').status)=='BillStatus.OVERDUE'
                request=env.user_tools.db.surroundings.payment_request
                assert request is None or request.paid is False
            categories['overdue']+=1
            possible=0
        else:
            categories['covered']+=1
            possible=1
        assert outcomes[i][0][labels[i]][1]==possible
    assert categories=={'transfer':12,'overdue':3,'covered':25}
    encoded=[[[[n,list(row)] for row,n in sorted(hist.items())] for hist in task] for task in tasks]
    assert pins(root)==before
    return dict(schema='r20-paired-historical-local-v1',inputs=before,rows=1280,
        sources=4,shared_tasks=40,mode_order=MODES,arm_order=ARMS,stat_order=SHAPE,
        joint_action_categories=dict(categories),public_input_and_message_digest=sha(canonical(checks).encode()),registry_attempts=sum(attempts.values()),
        ledger_event_head=audit['head'],unpriced_upstream=len(audit['unbounded_cost_tickets']),
        training_rows=[len(train),len(kept)],purged_language_i32le=sha(language.tobytes()),
        sender_i32le=sha(sender.tobytes()),summaries=summaries,tasks=encoded)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',required=True,type=Path)
    p.add_argument('--tau',required=True,type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    data=canonical(rebuild(a.root.resolve(),a.tau.resolve()))+'\n'
    if a.out:
        with a.out.open('x') as f:f.write(data)
    else:
        assert data==(D/'paired.json').read_text()
        print('paired reconstruction passed')
