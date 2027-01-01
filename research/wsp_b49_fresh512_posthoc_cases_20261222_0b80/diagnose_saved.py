"""Four fixed posthoc cases: sealed bytes and saved first-hit records only."""
import hashlib,json,math,os,re,resource,signal,stat,struct,sys,time,zlib
from pathlib import Path
from fractions import Fraction as F
ROOT=Path('/home/qian-qi/wsp0b80-b49-fresh512-confirmation-v1/delivery/posthoc_four_cases_v1')
KEY='wsp0b80-fresh512-four-saved-cases-posthoc-once-v1'
T0,C0=time.monotonic(),time.process_time()
COUNTS=dict(reads_started=0,reads_verified=0,charged_read_bytes=0,expanded_bytes=0,cases_started=0,cases_completed=0,
    decoded_state_snapshots=0,saved_first_hit_rows=0,action_pairs_scanned=0,scalar_subtractions=0,new_Actor=0,new_DP=0,new_PMF=0,new_BFS=0)
def need(ok,msg):
    if not ok: raise ValueError(msg)
def check(): need(time.process_time()<5 and time.monotonic()-T0<10,'diagnostic resource cap')
def encode(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def frac(s):
    need(type(s) is str and len(s)<=10000 and re.fullmatch(r'-?[0-9]+(?:/[1-9][0-9]*)?',s),'saved Fraction spelling')
    q=F(s);need(max(q.numerator.bit_length(),q.denominator.bit_length())<=16384,'Fraction bits');return q
def read(ref):
    check();COUNTS['reads_started']+=1;COUNTS['charged_read_bytes']+=ref['bytes']
    need(0<=ref['bytes']<=8<<20 and COUNTS['charged_read_bytes']<=16<<20,'read limits')
    fd=os.open(ref['path'],os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==ref['bytes'],'regular exact extent')
        with os.fdopen(fd,'rb',closefd=False) as f:b=f.read(a.st_size+1)
        c=os.fstat(fd);need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
            (c.st_dev,c.st_ino,c.st_size,c.st_mtime_ns,c.st_ctime_ns),'stable fd')
    finally:os.close(fd)
    need(len(b)==ref['bytes'] and sha(b)==ref['sha256'],'complete pinned original bytes')
    COUNTS['reads_verified']+=1;return b
def expanded(ref):
    b=read(ref);left=min(8<<20,(16<<20)-COUNTS['expanded_bytes']);need(left>=0,'expansion remaining')
    d=zlib.decompressobj(31);raw=d.decompress(b,left+1);COUNTS['expanded_bytes']+=len(raw)
    need(len(raw)<=left and d.eof and not d.unused_data and not d.unconsumed_tail,'complete bounded gzip')
    return raw
def save(name,x):
    b=encode(x);need(len(b)<=(4<<20)-8192,'output file cap with terminal reserve');p=ROOT/'output_once'/name
    with open(p,'xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return dict(path=str(p),bytes=len(b),sha256=sha(b))
def snapshot(i,world,packed,parent,exact,record):
    COUNTS['decoded_state_snapshots']+=1;n=len(parent);need(0<=i<n,'state axis')
    result=dict(state_index=i,state=world['states'][i],legal_mask=world['masks'][i],arms={})
    for arm,offset,actions in [('parent',0,parent),('exact_active',50,exact)]:
        b=packed[(82*i+offset)*8:(82*i+offset+8)*8];vals=struct.unpack('<8d',b)
        need(all(math.isfinite(v) for v in vals),'finite stored selected words');mask=world['masks'][i]
        legal=[a for a in range(6) if mask[a]];need(legal and max(legal,key=lambda a:vals[a])==actions[i],'saved first-index action')
        result['arms'][arm]=dict(action=actions[i],Q=list(vals[:6]),belief=vals[6],logit=vals[7],first8_F64le_hex=b.hex(),
            saved_occupancy={law:next((mass for si,mass in record['laws'][law][arm]['occupancy'] if si==i),'0') for law in ('learned','independent')})
    need(packed[82*i*8:(82*i+4)*8]==packed[(82*i+50)*8:(82*i+54)*8],'protected selected Q0..Q3')
    return result
def main():
    os.umask(0o077);sys.set_int_max_str_digits(10000)
    resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(256<<20,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,)*2);resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    need(os.getpriority(os.PRIO_PROCESS,0)>=15 and sys.flags.isolated and sys.flags.dont_write_bytecode,'isolated nice15')
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('diagnostic wall')));signal.alarm(10)
    pp=ROOT/'PROTOCOL_FROZEN.json';need(pp.stat().st_size<=65536,'protocol bootstrap cap')
    protocol_raw=read(dict(path=str(pp),bytes=pp.stat().st_size,sha256=sys.argv[1]))
    protocol=json.loads(protocol_raw);need(protocol['event_key']==KEY and protocol['status']=='FROZEN_AUTHORIZED_SAVED_READ','frozen identity')
    read(protocol['source']);index=json.loads(read(protocol['input_index']));out=ROOT/'output_once';out.mkdir(exist_ok=False)
    save('ONCE.lock',dict(key=KEY));save('START.json',dict(key=KEY,protocol_sha256=sys.argv[1],posthoc=True))
    allowed={index['top_result']['path'],*(r['path'] for r in index['phase_seals'].values())}
    def audit(event,args):
        if event=='open':
            target=args[0]
            if isinstance(target,int):return
            p=os.path.abspath(os.fspath(target));need(p in allowed or p.startswith(str(out)+'/'),'closed read/write scope')
        if event.startswith(('socket.','subprocess.')) or event in ('os.system','os.fork','os.posix_spawn'):raise RuntimeError('no network/process')
    sys.addaudithook(audit)
    top=json.loads(read(index['top_result']));need(top['complete'] and top['event_key']=='wsp0b80-b49-fresh512-five-arm-confirmation-once-v1','original complete event')
    maps={}
    for phase,ref in index['phase_seals'].items():
        need(top['phase_seals'][phase]==ref,'original top-to-seal join');s=json.loads(read(ref))
        need(s['complete'] and s['phase']==phase,'complete phase');maps[phase]={r['path']:r for r in s['files']}
    role_phase=dict(allowed='generation',packed='actor',parent_actions='actor',exact_actions='actor',actor_metadata='actor',root_record='evaluation')
    for c in index['cases']:
        for role,ref in c['roles'].items():need(maps[role_phase[role]][ref['path']]==ref,'sealed selected role')
    for c in index['cases']:allowed.update(r['path'] for r in c['roles'].values())
    need([c['ordinal'] for c in index['cases']]==[415,398,1,332] and index['role_count']==24,'fixed posthoc axis')
    results=[];scalar_names=('mean','cvar95','calls','continuation','completion','fees','first_hit_vs_parent','root_brier')
    for c in index['cases']:
        check();COUNTS['cases_started']+=1;r=c['roles']
        world=json.loads(expanded(r['allowed']));packed=expanded(r['packed'])
        parent=read(r['parent_actions']);exact=read(r['exact_actions']);meta=json.loads(read(r['actor_metadata']))
        record=json.loads(expanded(r['root_record']));n=len(parent)
        need(1<=n<=5461 and len(exact)==n and len(packed)==n*82*8,'full saved action and packed word axes')
        need(world['root']==0 and len(world['states'])==len(world['masks'])==n,'saved state/mask extent')
        need(meta['ordinal']==record['ordinal']==c['ordinal'] and meta['case_id']==record['case_id']==c['case_id']
             and meta['states']==record['states']==n and meta['split']==record['split'],'case metadata join')
        need(record['source_allowed']==r['allowed'] and meta['packed']==r['packed']
             and record['source_actions']['parent']==meta['actions']['parent']==r['parent_actions']
             and record['source_actions']['exact_active']==meta['actions']['exact_active']==r['exact_actions'],'original role join')
        COUNTS['action_pairs_scanned']+=n
        changed=[i for i in range(n) if parent[i]!=exact[i]]
        need(len(changed)==meta['changed_actions']['exact_active'],'saved complete changed-action count')
        chosen={0};law_rows={}
        for law in ('learned','independent'):
            a=record['laws'][law]['parent'];b=record['laws'][law]['exact_active'];nodes=b['first_hit_nodes']
            COUNTS['saved_first_hit_rows']+=len(nodes);need(len(nodes)<=n,'bounded saved first hits')
            for i,mass in nodes:
                need(type(i) is int and 0<=i<n and frac(mass)>0 and parent[i]!=exact[i],'saved positive first disagreement')
                chosen.add(i)
            earliest=min((world['states'][i]['tick'] for i,_ in nodes),default=None)
            delta={}
            for name in scalar_names:
                x,y=frac(b[name]),frac(a[name]);need(x.denominator.bit_length()+y.denominator.bit_length()<=32770,'bounded subtraction intermediate')
                v=x-y;need(max(v.numerator.bit_length(),v.denominator.bit_length())<=16384,'delta bits')
                delta[name]=str(v);COUNTS['scalar_subtractions']+=1
            arms={}
            for arm,saved,offset in [('parent',a,0),('exact_active',b,50)]:
                need(saved['root_scoring_source']['actor_belief_word']==packed[(offset+6)*8:(offset+7)*8].hex(),'root belief original word')
                arms[arm]={k:saved[k] for k in (*scalar_names,'payoff','first_hit_nodes','root_scoring_source')}
            need(a['root_scoring_source']['law_posterior_root']==b['root_scoring_source']['law_posterior_root'],'same root law posterior')
            law_rows[law]=dict(arms=arms,delta_exact_minus_parent=delta,
                saved_first_hit_nodes=nodes,earliest_saved_first_hit_tick=earliest,
                earliest_saved_first_hit_state_indices=[i for i,_ in nodes if world['states'][i]['tick']==earliest],
                first_hit_source='original evaluation first_hit_nodes; no new occupancy or support propagation')
        states=[snapshot(i,world,packed,parent,exact,record) for i in sorted(chosen)]
        results.append(dict(ordinal=c['ordinal'],case_id=c['case_id'],split=record['split'],states=n,public=world['public'],
            selection_reason_posthoc=c['selection_reason_posthoc'],all_changed_state_indices=changed,
            root_and_saved_first_hit_snapshots=states,laws=law_rows,source_roles=r))
        COUNTS['cases_completed']+=1
    need(COUNTS['cases_completed']==4 and COUNTS['scalar_subtractions']==64,'complete fixed four-case diagnosis')
    analysis=dict(schema='hepta.fresh512-four-saved-cases-posthoc.v1',complete=True,posthoc_exposed_case_explanation=True,
        no_new_confirmation_score=True,original_science_event=top['event_key'],original_result=index['top_result'],
        original_statistics=index['statistics'],protocol_sha256=sys.argv[1],counts=COUNTS.copy(),cases=results,
        cost_snapshot_before_result=dict(cpu_process=time.process_time(),wall_after_import=time.monotonic()-T0),
        scope='Exact scalar subtraction, saved-array lookup and saved first-hit/PMF copies; no new policy, model, graph, BFS, occupancy or PMF.')
    ref=save('RESULT.private.json',analysis)
    save('END.json',dict(complete=True,result=ref,counts=COUNTS.copy(),cpu_process=time.process_time(),wall_after_import=time.monotonic()-T0))
    for p in (out,ROOT):
        allowed.add(str(p));fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    need(sum(p.stat().st_size for p in out.iterdir() if p.is_file())<=4<<20,'total output cap')
    print(json.dumps(dict(complete=True,key=KEY,result=ref,cpu_process_after_fsync=time.process_time(),wall_after_import=time.monotonic()-T0),separators=(',',':')),flush=True)
    check();signal.alarm(0)

if __name__=='__main__':
    try:main()
    except BaseException as exc:
        try:
            if (ROOT/'output_once').is_dir():save('FAILURE.json',dict(type=type(exc).__name__,message=str(exc)[:2048],counts=COUNTS,no_retry=True))
        except BaseException:pass
        sys.stderr.write(type(exc).__name__+': '+str(exc)[:2048]+'\n');sys.stderr.flush();sys.exit(1)
