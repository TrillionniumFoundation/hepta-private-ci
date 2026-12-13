"""R9 two-authority SQLite ledger, same HIA per item. One ordered stream and 36 replays."""
from wire import *
import resource,hashlib,tempfile,shutil
HERE=Path(__file__).resolve().parent
REF=HERE/'ref9'
REPS=12
MODES=('static','idle_pair','warm_move','cold_move','before_ack','after_ack')
def pair_cpu():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return int((r.ru_stime+r.ru_utime)*1e9)+cpu()
def ledger_inputs():
    truth=list(csv.DictReader((REF/'truth.csv').read_text().splitlines()))
    source=json.loads((REF/'requests.json').read_text())
    expected=[];new_hits=old_hits=0
    for sample,key in zip(source,truth,strict=True):
        assert sample['id']==key['id']
        chosen=max(sample['facts'],key=lambda r:r[1]+2*r[2]+7*r[3])[0]
        old=max(sample['facts'],key=lambda r:r[1]+2*r[2]+r[3]+r[4]//3)[0]
        assert old==int(key['old']) and chosen!=old
        new_hits+=int(chosen==int(key['true']));old_hits+=int(old==int(key['true']))
        expected.append(chosen)
    assert (len(expected),new_hits,old_hits)==(36,13,12)
    return expected
def run_one(base,tmp,mode,rep,expected):
    for side in ('A','B'):
        dest=tmp/side
        (dest/'build').mkdir(parents=True)
        shutil.copyfile(base/'score.so',dest/'build/score.so')
        shutil.copyfile(REF/'requests.json',dest/'requests.json')
    procs={};events=[];outages=[];wire=0;confirmed=0;boot=0
    def spawn(side):
        nonlocal boot
        assert side not in procs
        t=clock()
        p,s=launch(HERE/'owner.py',tmp/side,side)
        assert s.recv(1)==b'R'
        procs[side]=(p,s)
        boot+=clock()-t
    def shutdown(side):
        stop(procs.pop(side))
    def rpc(side,op,*args,crash=0):
        nonlocal wire
        p,s=procs[side]
        data=encode([op,*args])
        send(s,data);b=s.recv(65536)
        if op in ('freeze','activate'):
            wire+=len(data)+len(b)
        if crash:
            assert not b and p.wait(timeout=15)==crash
            s.close();procs.pop(side)
            return
        return json.loads(b)
    active='A';other='B';version=0
    pair=mode not in ('static','cold_move')
    swap=mode not in ('static','idle_pair')
    inject=mode in ('before_ack','after_ack')
    cpu0=pair_cpu();t0=clock()
    spawn(active)
    if pair:spawn(other)
    init=clock()-t0
    first_pss=sum(stats(s)['pss']for p,s in procs.values())
    expected_state=[]
    start=clock();issued=start
    for i,doc in enumerate(expected):
        if swap and i in (12,24):
            freeze=clock()
            if inject:
                before=mode=='before_ack'
                rpc(active,'freeze',version,'before'if before else 'after',crash=73 if before else 74)
                # No confirmed predecessor receipt. The candidate cannot accept even the next generation.
                result=rpc(other,'do',i,version+1)
                assert result[1]=='closed';confirmed+=1
                spawn(active)
            block=rpc(active,'freeze',version,'normal')
            assert block['items']==expected_state and block['epoch']==version+1
            frozen=clock()
            if not pair:
                shutdown(active)
                spawn(other)
            else:
                assert rpc(active,'do',i,version)[1]=='closed'
            if inject:
                rpc(other,'activate',block,'before'if before else 'after',crash=75 if before else 76)
                spawn(other)
            status=rpc(other,'activate',block,'normal')
            assert status==('seen'if mode=='after_ack'else 'active')
            resumed=clock()
            assert rpc(other,'do',i,version)[1]=='closed'
            outages.append((frozen-freeze,resumed-frozen,resumed-freeze))
            version+=1;active,other=other,active
        reply=rpc(active,'do',i,version)
        now=clock()
        assert reply==[i,'done',doc,version]
        expected_state.append([i,doc,version,1])
        events.append(now-issued);issued=now
    service=issued-start
    assert sum(events)==service
    checks=clock()
    replay=[]
    for i,doc in enumerate(expected):
        t=clock()
        old=rpc(active,'do',i,0)
        replay.append(clock()-t)
        assert old==[i,'prior',doc,expected_state[i][2]]
    assert rpc(active,'content')==expected_state
    state=rpc(active,'state')
    assert state['rows']==state['charges']==36 and state['head'][:2]==[version,1]
    assert state['digest']==hashlib.sha256(encode(expected_state)).hexdigest()
    if pair:assert rpc(other,'state')['head'][1]==0
    check_ns=clock()-checks
    end_pss=sum(stats(s)['pss']for p,s in procs.values())
    for side in list(procs):shutdown(side)
    gross=clock()-t0
    charge=pair_cpu()-cpu0
    return dict(mode=mode,rep=rep,workers=1+int(pair),initial_ns=init,all_boot_ns=boot,service_ns=service,
        initial_service_ns=init+service,verify_ns=check_ns,gross_ns=gross,life_cpu_ns=charge,
        first_pss_kib=first_pss,final_pss_kib=end_pss,moves=version,
        snapshot_wire=wire,crashes=4 if inject else 0,unconfirmed_denied=confirmed,
        freeze_ns=sum(v[0]for v in outages),activate_ns=sum(v[1]for v in outages),
        outage_ns=sum(v[2]for v in outages),worst_gap_ns=max([v[2]for v in outages]or[0]),
        request_p50_ns=quant(events,50),request_p95_ns=quant(events,95),request_max_ns=max(events),
        replay_p95_ns=quant(replay,95),charges=state['charges'],readbacks=len(replay),hits=13,old=12,
        ledger_digest=state['digest'])
def main(build,out):
    expected=ledger_inputs();rows=[]
    for i in range(REPS):
        seq=MODES[i%len(MODES):]+MODES[:i%len(MODES)]
        for mode in (seq if i<len(MODES)else seq[::-1]):
            with tempfile.TemporaryDirectory(dir=build)as tmp:
                rows.append(run_one(build,Path(tmp),mode,i,expected))
        print('rep',i,flush=True)
    save(out/'handoff.csv',rows)
if __name__=='__main__':
    main(*[Path(x).resolve()for x in sys.argv[1:3]])
