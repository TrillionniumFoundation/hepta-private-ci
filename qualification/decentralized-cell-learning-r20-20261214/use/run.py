"""Exercise purpose accounting with retained tau2 inputs; all effects remain local."""
import argparse
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import copy
from fractions import Fraction as F
import json
import lzma
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

from account import Book, digest, enc, sha, purpose_key
from replay import Engine, MODES, bundle, extract, file_sha, read, registry, simulations, vector

HERE = Path(__file__).resolve().parent
PRICE = F(1,1000000)   # Declared arithmetic fixture, not a measured monetary price.
UPSTREAM = digest('unpriced-extraction-training-native-table-admin-research-audit')


def save(path, obj):
    with Path(path).open('x') as f:
        f.write(enc(obj)+'\n')


def wait_file(path):
    start = time.monotonic()
    while not Path(path).exists():
        if time.monotonic()-start > 20:
            raise TimeoutError('local concurrency barrier')
        time.sleep(.01)


def archive(path, output):
    raw = Path(path).read_bytes(); zipped = lzma.compress(raw,preset=6)
    save(output, dict(schema='r20-local-use-sqlite-v1',codec='xz+base64',size=len(raw),
        sha256=sha(raw), compressed_sha256=sha(zipped),data=base64.b64encode(zipped).decode()))


def call(book, engine, reg, idx, label, claim=None):
    snap = book.snapshot()
    token = digest(['local-physical-call', label])
    if claim is None:
        claim = engine.expected(reg,snap)
    # A stale claim still pays for its attempted verification.
    revision = claim.get('revision')
    ticket_revision = revision if type(revision) is int and revision > 0 else snap['revision']
    book.start(token,idx,reg['purpose'],ticket_revision,PRICE)
    t = time.process_time_ns()
    result = book.consume(token,claim,engine.verifier(book))
    book.finish(token,PRICE,PRICE,time.process_time_ns()-t)
    return result


def worker(a):
    book = Book(a.db)
    engine = Engine(read(a.bundle),a.wire)
    snap = book.snapshot()
    if a.role == 'withdraw':
        if a.ready: Path(a.ready).write_text('prepared')
        if a.gate: wait_file(a.gate)
        ok = book.move(snap['revision'],snap['deployment'],digest(['withdraw',a.label]),False)
        book.close()
        print(enc(dict(role='withdraw',changed=ok)))
        return
    reg = book.registered(a.purpose)
    claim = engine.expected(reg,snap)
    token = digest(['worker-call',a.label])
    book.start(token,a.idx,a.purpose,snap['revision'],PRICE)
    def barrier():
        if a.ready: Path(a.ready).write_text('prepared')
        if a.gate: wait_file(a.gate)
    if not a.hold_lock:
        barrier()
    t = time.process_time_ns()
    result = book.consume(token,claim,engine.verifier(book),
        before_commit=barrier if a.hold_lock else None,crash=a.crash=='before')
    if a.crash == 'after':os._exit(78)
    book.finish(token,PRICE,PRICE,time.process_time_ns()-t)
    book.close()
    print(enc(dict(role='consume',status=result)))


def run(a):
    out = a.output.resolve()
    out.mkdir(exist_ok=False)
    wire = (a.telecom/'wire.py').resolve()
    manifest = read(a.telecom/'manifest.json')
    panel = extract(a.tau,manifest)
    material = bundle(a.intent,a.telecom)
    assert panel['overlap'] == material['expected_overlap'] == dict(text=602,encoding=602)
    save(out/'panel.json',panel); save(out/'bundle.json',material)
    engine = Engine(material,wire)
    reg = registry(panel)
    deploy, frontier = engine.deployment(), digest('local-unverified-source-frontier-initial')
    frozen = dict(source={p.name:file_sha(p) for p in HERE.iterdir()
        if p.is_file() and (p.suffix=='.py' or p.name=='PROTOCOL.md')},
        external=material['source_pins'],panel_sha256=file_sha(out/'panel.json'),
        bundle_sha256=file_sha(out/'bundle.json'),profile='original-ridge-v1')
    save(out/'FROZEN.json',frozen)

    # Chunk-boundary/string escape parser control, with no network/data access.
    fixture=out/'stream_fixture.tmp'
    sample=[dict(id='a', messages=[dict(content='x'*70000+'}"[,\\"')]),dict(id='b',v=[1,2,3])]
    fixture.write_text('{\n    "simulations": [\n'+',\n'.join(map(enc,sample))+'\n    ]\n}\n')
    assert list(simulations(fixture)) == sample
    fixture.unlink()

    main = Book.create(out/'main.sqlite',reg,deploy,frontier)
    main.start(UPSTREAM,2**63-1,'unpriced-workflow',1,None,external=True)
    totals={mode:[0]*5 for mode in MODES}
    direct_errors = 0
    for i,r in enumerate(reg):
        claim = engine.expected(r,main.snapshot())
        x = vector(r['input_hex'])+[1]
        z = [sum(v*w[j] for v,w in zip(x,material['weights_q24'])) for j in range(5)]
        direct_errors += int(z != claim['logits_q24'])
        assert call(main,engine,r,i,'main-'+str(i),claim) == 'committed'
        totals[r['mode']] = [a+b for a,b in zip(totals[r['mode']],claim['terminal']['metrics'])]
    assert direct_errors == 0
    names=['success','clean','writes','extra','reads']
    for mode in MODES:
        assert dict(zip(names,totals[mode])) == {k:material['expected'][mode][k] for k in names}
    before=main.statistics()
    assert all(v['task_denominator']==40 and v['planned_uses']==640 and v['eligible_uses']==640
               and v['clean']==394 and v['mean_clean_bounds']==['197/320','197/320'] for v in before.values())
    good = next(r for r in reg if r['mode']=='original' and engine.expected(r,main.snapshot())['terminal']['metrics'][1])
    for i in range(64):
        assert call(main,engine,good,20000+i,'duplicate-'+str(i)) == 'replay'
    after=main.statistics()
    assert before == after
    try:main.cost()
    except ValueError as err:refusal=str(err)
    else:raise AssertionError('unknown full-workflow cost must refuse an interval')
    local_cost=main.cost(exclude=(UPSTREAM,))
    assert local_cost['interval']==['21/15625','21/15625']

    # The second database is an explicit counterexample to GLOBAL use uniqueness.
    control = Book.create(out/'control.sqlite',reg,deploy,frontier)
    control.start(UPSTREAM,2**63-1,'unpriced-workflow',1,None,external=True)
    tests=[]
    alias=copy.deepcopy(reg[0]);alias['descriptor']['source_sha256']='0'*64
    assert purpose_key(alias['descriptor'])==reg[0]['purpose']
    try:Book.create(out/'repackaged_alias.sqlite',reg+[alias],deploy,frontier)
    except ValueError:pass
    else:raise AssertionError('repackaged provenance must not create a new purpose')
    assert not (out/'repackaged_alias.sqlite').exists()
    tests.append(dict(name='repackaged-source-same-occurrence',outcome='duplicate-purpose-refused'))
    def check(label,r,idx,want,claim=None):
        got=call(control,engine,r,idx,label,claim)
        assert got==want,(label,got,want)
        tests.append(dict(name=label,outcome=got))
    original_claim=engine.expected(reg[0],control.snapshot())
    # Directly mutate returned structures (no deepcopy hiding reference aliases).
    sealed_deploy=enc(engine.deployment())
    returned=engine.deployment();returned['encoder']['dimensions']=1
    returned['decoder']['goal_order'][0]='changed';returned['source_pins'].clear()
    assert enc(engine.deployment())==sealed_deploy
    saved_claim=enc(original_claim)
    original_claim['terminal']['metrics'][1]^=1
    assert enc(engine.expected(reg[0],control.snapshot()))==saved_claim
    original_claim=engine.expected(reg[0],control.snapshot())
    mutated=copy.deepcopy(material);other_engine=Engine(mutated,wire)
    mutated['terminal'][0][0][0][1]^=1;mutated['weights_q24'][0][0]+=1
    assert enc(other_engine.expected(reg[0],control.snapshot()))==saved_claim
    tests.append(dict(name='returned-data-and-constructor-input-aliases',outcome='reference-remained-immutable'))
    check('same-purpose-other-database',reg[0],10,'committed')
    check('same-purpose-other-idx',reg[0],11,'replay')
    check('same-idx-other-purpose',reg[2],10,'idx_conflict')
    stale=engine.expected(reg[2],control.snapshot())
    assert control.move(1,engine.deployment(2),digest('semantic-head-generation-2'),True)
    assert stale['logits_q24']==engine.expected(reg[2],control.snapshot())['logits_q24']
    check('old-claim-after-head-change',reg[2],12,'stale_or_withdrawn',stale)
    check('new-head-same-used-purpose',reg[0],13,'purpose_already_consumed_by_another_claim')
    check('new-head-unused-purpose',reg[2],14,'committed')
    assert control.move(2,engine.deployment(2),digest('withdraw-generation-2'),False)
    check('claim-while-withdrawn',reg[4],15,'stale_or_withdrawn')
    assert control.move(3,deploy,frontier,True)
    check('restore-same-bytes-does-not-refresh-old-claim',reg[0],16,'stale_or_withdrawn',original_claim)
    check('restore-cannot-reconsume-purpose',reg[0],17,'purpose_already_consumed_by_another_claim')
    assert not control.move(1,deploy,frontier,True)
    tests.append(dict(name='stale-compare-and-swap',outcome='refused'))
    variants={
        'wrong-message':lambda c:c.update(message=(c['message']+1)%6),
        'wrong-terminal':lambda c:c['terminal']['metrics'].__setitem__(1,1-c['terminal']['metrics'][1]),
        'wrong-input':lambda c:c.update(input_sha256='0'*64),
        'wrong-task':lambda c:c.update(task_key='0'*64),
        'wrong-head':lambda c:c.update(head='0'*64),
        'float-revision':lambda c:c.update(revision=float(c['revision'])),
        'boolean-revision':lambda c:c.update(revision=True),
        'float-logit':lambda c:c['logits_q24'].__setitem__(0,float(c['logits_q24'][0]))}
    for i,(label,change) in enumerate(variants.items()):
        c=copy.deepcopy(engine.expected(reg[6],control.snapshot()));change(c)
        check(label,reg[6],30+i,'invalid_claim',c)
    fake=copy.deepcopy(reg[6]);fake['purpose']=digest('invented-use-nonce')
    fakeclaim=engine.expected(fake,control.snapshot())
    check('unregistered-purpose',fake,50,'invalid_claim',fakeclaim)
    for value in (True,1.0,-1,2**63):
        try:control.start(digest(['invalid-idx',str(value)]),value,reg[6]['purpose'],4,PRICE)
        except ValueError:pass
        else:raise AssertionError('noncanonical request idx accepted')
    for token in (None,'',1,'not-a-digest'):
        try:control.start(token,80,reg[6]['purpose'],4,PRICE)
        except ValueError:pass
        else:raise AssertionError('noncanonical execution token accepted')
    exclusive=digest('one-physical-verification-only')
    control.start(exclusive,80,reg[6]['purpose'],4,PRICE)
    try:control.finish(exclusive,0,0)
    except ValueError:pass
    else:raise AssertionError('prepaid consume must be impossible')
    try:control.consume(UPSTREAM,original_claim,engine.verifier(control))
    except ValueError:pass
    else:raise AssertionError('external cost ticket must not authorize a use')
    c=engine.expected(reg[6],control.snapshot())
    entered,release=out/'exclusive.ready',out/'exclusive.gate'
    verifier_calls=[]
    def contender(first):
        b=Book(out/'control.sqlite')
        def verify(r,claim):
            verifier_calls.append(first)
            if first:
                entered.write_text('in-verifier');wait_file(release)
            return engine.expected(r,b.snapshot(claim['revision']))
        try:return b.consume(exclusive,c,verify)
        except ValueError as e:return str(e)
        finally:b.close()
    with ThreadPoolExecutor(2) as pool:
        one=pool.submit(contender,True);wait_file(entered)
        two=pool.submit(contender,False)
        assert two.result(timeout=20)=='live unclaimed execution ticket required'
        release.write_text('go')
        assert one.result(timeout=20)=='committed'
    assert verifier_calls==[True]
    control.finish(exclusive,PRICE,PRICE)
    tests.append(dict(name='single-ticket-concurrent-verification-and-finish-order',outcome='one-verifier-call'))
    uncapped_but_known=digest('known-external-cost-with-no-prior-cap')
    control.start(uncapped_but_known,81,'external-known-price-fixture',4,None,external=True)
    prior=control.cost(exclude=(UPSTREAM,uncapped_but_known))['interval']
    control.finish(uncapped_but_known,2*PRICE,2*PRICE)
    after_known=control.cost(exclude=(UPSTREAM,))['interval']
    assert [F(x)+2*PRICE for x in prior]==list(map(F,after_known))
    tests.append(dict(name='known-external-cost-without-cap',outcome='included-in-finite-cost-sum'))

    # Workers run in separate Python processes.  File gates arrange overlapping
    # invocations, while SQLite's one transaction decides the linearization order.
    def process(role,label,r=None,idx=0,ready=None,gate=None,hold=False,crash='none'):
        cmd=[sys.executable,'-B',str(HERE/'run.py'),'worker','--db',str(out/'control.sqlite'),
             '--bundle',str(out/'bundle.json'),'--wire',str(wire),'--role',role,'--label',label,
             '--idx',str(idx),'--crash',crash]
        if r:cmd+=['--purpose',r['purpose']]
        if ready:cmd+=['--ready',str(ready)]
        if gate:cmd+=['--gate',str(gate)]
        if hold:cmd+=['--hold-lock']
        return subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    def done(p,exitcode=0):
        text,error=p.communicate(timeout=30)
        assert p.returncode==exitcode and not error,(p.returncode,error)
        return json.loads(text) if text else dict(exit=p.returncode)
    races=[]
    with ThreadPoolExecutor(4) as pool:
        def race_one(i):
            return done(process('consume','same-use-race-'+str(i),reg[8],100+i))
        simultaneous=list(pool.map(race_one,range(4)))
    assert Counter(v['status'] for v in simultaneous)==dict(committed=1,replay=3)
    races.append(dict(name='four-idx-one-purpose',results=simultaneous))

    ready,gate=out/'withdraw_first.ready',out/'withdraw_first.gate'
    p=process('consume','withdraw-before-commit',reg[10],110,ready,gate)
    wait_file(ready)
    snap=control.snapshot();assert control.move(snap['revision'],deploy,digest('ordered-withdraw-first'),False)
    gate.write_text('go');got=done(p);assert got['status']=='stale_or_withdrawn'
    races.append(dict(name='withdraw-first-overlapping',result=got,current=control.statistics()))
    snap=control.snapshot();assert control.move(snap['revision'],deploy,digest('reactivate-1'),True)

    ready,gate=out/'commit_first.ready',out/'commit_first.gate'
    p=process('consume','commit-before-withdraw',reg[12],112,ready,gate,hold=True)
    wait_file(ready)
    attempted=out/'withdraw_blocked.ready'
    w=process('withdraw','withdraw-blocked-on-consumer-lock',ready=attempted)
    wait_file(attempted);gate.write_text('go')
    got,withdrew=done(p),done(w)
    assert got['status']=='committed' and withdrew['changed']
    assert all(v['eligible_uses']==0 and v['mean_clean_bounds']==['0','1'] for v in control.statistics().values())
    races.append(dict(name='commit-first-overlapping',result=got,withdrawal=withdrew,
                      historical_record_retained=True,current_eligible=0))
    for i in range(4):
        snap=control.snapshot();assert control.move(snap['revision'],deploy,digest(['race-reactivate',i]),True)
        c_ready,w_ready,gate=out/f'c{i}.ready',out/f'w{i}.ready',out/f'both{i}.gate'
        p=process('consume','unordered-'+str(i),reg[14+2*i],120+i,c_ready,gate)
        w=process('withdraw','unordered-withdraw-'+str(i),ready=w_ready,gate=gate)
        wait_file(c_ready);wait_file(w_ready);gate.write_text('go')
        got,withdrew=done(p),done(w)
        assert got['status'] in ('committed','stale_or_withdrawn') and withdrew['changed']
        assert all(v['eligible_uses']==0 for v in control.statistics().values())
        races.append(dict(name='unordered-'+str(i),result=got,withdrawal=withdrew,current_eligible=0))

    snap=control.snapshot();assert control.move(snap['revision'],deploy,digest('crash-controls-active'),True)
    crash_before=done(process('consume','crash-before',reg[60],160,crash='before'),77)
    assert control.db.execute('SELECT 1 FROM consumed WHERE purpose=?',(reg[60]['purpose'],)).fetchone() is None
    check('retry-rolled-back-new-idx',reg[60],161,'committed')
    crash_after=done(process('consume','crash-after',reg[62],162,crash='after'),78)
    assert control.db.execute('SELECT 1 FROM consumed WHERE purpose=?',(reg[62]['purpose'],)).fetchone()
    check('retry-already-committed-new-idx',reg[62],163,'replay')
    control_cost=control.cost(exclude=(UPSTREAM,))
    assert len(control_cost['unfinished'])==2
    try:control.cost()
    except ValueError:pass
    else:raise AssertionError('control workflow should retain its unknown upstream cost')
    control_summary=control.statistics()
    assert all(v['task_denominator']==40 for v in control_summary.values())
    report=dict(schema='r20-local-use-reconciliation-v1',passed=True,profile='original-ridge-v1',
        new_user_samples=0,new_statistical_accounts=0,production_consumption=False,payment=False,
        global_unique_use_verified=False,owner_authenticated=False,whole_cost_bounded=False,
        new_native_hia_executed=False,new_rust_executed=False,
        terminal_source='retained-native-simulator-table',first_utterance_rows=640,planned_local_uses=1280,
        common_task_groups=40,source_trials_per_task=16,mode_count=2,
        input_overlap=panel['overlap'],integer_output_box=engine.box,direct_integer_errors=direct_errors,
        deployment=deploy,initial_head=digest(deploy),registry_root=main.snapshot()['registry_root'],
        actual_terminal_totals={m:dict(zip(names,v)) for m,v in totals.items()},
        initial_statistics=before,after_64_replays=after,physical_main_calls=1344,
        main_cost_local_fixture=local_cost,full_cost_refusal=refusal,
        counterexamples=dict(new_idx_only_would_count_1344_uses=True,
            replaying_one_clean_use_64_times=dict(correct_mean='197/320',
                invalid_attempt_weighted_mean=str(F(394+64,640+64))),
            same_purpose_in_two_local_databases=dict(accepted_by_both=True,global_uniqueness=False),
            perfect_within_task_dependence=dict(repetitions_per_task=32,variance_inflation_factor=32,
                iid_standard_error_underestimate='sqrt(32)'),
            registry_is_a_trusted_finite_allowlist=True),
        controls=tests,concurrency=races,crash_controls=[crash_before,crash_after],
        control_local_fixture=control_cost,control_current_statistics=control_summary,
        main_audit=main.audit_events(),control_audit=control.audit_events())
    save(out/'report.json',report)
    main.close();control.close()
    archive(out/'main.sqlite',out/'main_db.json');archive(out/'control.sqlite',out/'control_db.json')
    print(enc({k:report[k] for k in ('passed','first_utterance_rows','planned_local_uses','common_task_groups',
        'physical_main_calls','actual_terminal_totals','main_audit','control_audit')}))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('run')
    for key in ('tau','intent','telecom','output'):q.add_argument(key,type=Path)
    q=sub.add_parser('worker')
    for key in ('db','bundle','wire'):q.add_argument('--'+key,type=Path,required=True)
    q.add_argument('--role',choices=('consume','withdraw'),required=True)
    q.add_argument('--label',required=True)
    q.add_argument('--purpose')
    q.add_argument('--idx',type=int,default=0)
    q.add_argument('--ready',type=Path);q.add_argument('--gate',type=Path)
    q.add_argument('--hold-lock',action='store_true')
    q.add_argument('--crash',choices=('none','before','after'),default='none')
    args=p.parse_args()
    worker(args) if args.command=='worker' else run(args)
