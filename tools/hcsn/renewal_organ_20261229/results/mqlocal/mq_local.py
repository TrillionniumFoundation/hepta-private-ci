"""Read-only verification on original frozen parse outputs. No hidden target routes.
Only aggregate counts and entire-run digests leave memory. No new dataset supplied.
"""
from pathlib import Path
import sys,json,time,os,tempfile,platform
from collections import Counter,defaultdict
from hashlib import sha256
from contextlib import redirect_stdout
from io import StringIO

ROOT=Path(__file__).resolve().parent
PIN='6772a26da57ed22b75acdf1f8d58bee5cf8b4ce32913609958cf7c74d4323e9a'
SOURCE='f82091cbb668cef8f2537f79f1768af1840184450b347ff8c344336090ddc71e'
PRED='ac0462f0dfb0a44871668ffd345d02e580a1243f82338fbffd94ccb02c477f61'
ELF='15d1b97bc7adc7130ccf23069544a500a2bcd6894083ac5fcc0183c78d5ebcda'
REPAIR='55141ade271dea4260bfc595c1cfe7faeed4d3f6dd685231e43b12080f0474f5'
Q=1<<24
TOP=Q*Q-1
def check(x,why):
    if not x:raise ValueError(why)
def sha(b):return sha256(b).hexdigest()
def file(p):return sha(p.read_bytes())

def prepare(scripts,source,seal_dir,library):
    global Paths,mem,facts,runner,hia
    doc=(seal_dir/'seal.json').read_bytes()
    check(sha(doc)==PIN,'seal identity')
    seal=json.loads(doc)
    check(seal['source']==file(source)==SOURCE and seal['hia']==file(library)==ELF,'objects')
    check(seal['split']=='unseen' and seal['cases']==2400 and seal['gpu'] is False,'split')
    check({name:file(scripts/name) for name in seal['scripts']}==seal['scripts'],'script pins')
    check(file(ROOT/'fact_repair.py')==REPAIR,'local implementation')
    bank=(seal_dir/'predictions.jsonl').read_bytes()
    check(sha(bank)==PRED==seal['predictions'],'prediction identity')
    sys.path.insert(0,str(ROOT))
    from fact_repair import Paths
    sys.path.insert(0,str(scripts))
    import mq_runner as runner, mq_memory as mem, mq_facts as facts, hia_q38 as hia
    check(runner.sources()==seal['scripts'],'loaded source')
    check(hia.ELF==ELF and hia.Q==Q and hia.S==1<<38 and mem.MAX==TOP,'representation')
    # The locked loader verifies blob identity, unique IDs, three queries and order.
    items=facts.load(source)
    # Project away every non-request field, before path reconstruction.
    # The complete unedited parent table is built from original triples only.
    graph=defaultdict(set)
    names=defaultdict(set)
    for c in items:
        for (u,p,y),(name,_,label) in zip(c['orig']['triples'],c['orig']['triples_labeled'],strict=True):
            graph[u,p].add(y)
            names[u].add(name);names[y].add(label)
    cases=[]
    for c,line in zip(items[600:],bank.splitlines(),strict=True):
        f=json.loads(line)
        old=c['orig']['triples']
        ctrl=(old[0][0],tuple(p for _,p,_ in old))
        # A structured path is a separate control. No control fields enter English queries.
        edits={};text={}
        for (s,p,x),row in zip(c['orig']['edit_triples'],c['requested_rewrite'],strict=True):
            check(p==row['relation_id'] and x==row['target_new']['id'],'request mismatch')
            check((s,p) not in edits or edits[s,p]==x,'contradictory edits')
            edits[s,p]=x
            # Literal names are output rendering only, never supplied to path inference.
            text[x]=row['target_new']['str']
        check(not f['conflict'] and len(f['english'])==3,'coverage')
        en={k:convert(row['parse']) for k,row in enumerate(f['english'])}
        st={0:convert(ctrl)}
        audit=([row['votes'] for row in f['english']],[f['structured']])
        cases.append((en,st,edits,text,f['child'],audit))
    check(len(cases)==2400 and len(graph)==seal['base'],'lengths')
    return seal,graph,names,cases

def number(q):
    y=mem.qid(q)
    check(q=='Q'+str(y),'noncanonical id')
    return y

def convert(t):
    if t is None:return None
    s,r=t
    return number(s),tuple(r)

def reader(cell):
    def read(p,x):
        y=cell.get(('Q'+str(x),p))
        return None if y is None else number(y)
    return read

def direct(qs,read,*,terminal=None,memo=None,prior=None):
    out={}
    for i,(x,relations) in qs.items():
        tr=[]
        for j,p in enumerate(relations):
            k=(p,x)
            if memo is not None and k in memo:y=memo[k]
            elif prior is not None and k in prior:y=prior[k]
            else:
                y=(terminal if terminal is not None and j+1==len(relations) else read)(p,x)
                if memo is not None:memo[k]=y
            tr.append((p,x,y))
            if y is None:break
            x=y
        out[i]=tuple(tr)
    return out

def allkeys(traces):return {e[:2] for t in traces.values() for e in t}
def total(traces):return sum(map(len,traces.values()))
def last(t,initial):return t[-1][2] if t else initial

class Meter:
    def __init__(self,engine):
        self.e=engine
        self.count=defaultdict(Counter)
    def measure(self,k,fn):
        before=self.e.calls
        wall=time.perf_counter_ns();cpu=time.process_time_ns()
        v=fn()
        used=time.process_time_ns()-cpu;elapsed=time.perf_counter_ns()-wall
        delta=self.e.calls-before
        self.count[k].update(native=delta,cpu_ns=used,wall_ns=elapsed,invocations=1)
        return v,delta

def render(row,tr,mode,names,literals):
    if row is None:return [None,None,'parse']
    x=last(tr,row[0])
    if x is None:return [None,None,'gap'+str(len(tr))]
    s='Q'+str(x)
    a=names.get(s,())
    word=next(iter(a)) if len(a)==1 else None
    if mode!=0 and s in literals:word=literals[s]
    return [s,word,'complete' if word else 'unnamed']

def payload(record,tr,cell):
    # Reconstruct every pair and its rejection type from physical point addresses.
    # This is a consistency check *after* both path evaluations.
    prev=record[0]
    check(len(tr)<=len(record[1]),'path length')
    evidence=[]
    for j,(p,x,y) in enumerate(tr):
        check(record[1][j]==p and prev==x,'discontinuous')
        block,slot=divmod(x,10)
        page=cell.lookup((p,block))
        a,b=page[2*slot:2*slot+2]
        check((a|b)&((1<<14)-1)==0,'noninteger Q38')
        raw=Q*(a>>14)+(b>>14)
        check((raw if 0<raw<TOP else None)==y,'native disagreement')
        evidence.append((p,x,a,b))
        prev=y
    check((prev is None) or len(tr)==len(record[1]),'premature end')
    return tuple(evidence)

def commit(d,records):
    d.update(json.dumps(records,ensure_ascii=True,separators=(',',':')).encode())
    d.update(b'\n')

def run_arm(i,tag,queries,sealed,parent,cell,meter,prior,delta,rev,names,literals,count,digests):
    qs={j:z for j,z in queries.items() if z is not None}
    rp,rc=reader(parent),reader(cell)
    def measure(k,fn):return meter.measure(tag+'/'+k,fn)
    base,nbase=measure('parent_direct',lambda:direct(qs,rp))
    cache,ncapture=measure('parent_index',lambda:Paths.capture(qs,rp))
    check(dict(cache.traces)==base,'parent index')
    terminal,nterm=measure('terminal_control',lambda:direct(qs,rp,terminal=rc))
    def warmed(p,x):
        k=p,x
        return prior[k] if k in prior else rc(p,x)
    # Cyclic order balances position. No output from one trial seeds another.
    jobs=[('full',lambda:direct(qs,rc)),
          ('memo',lambda:direct(qs,rc,memo={})),
          ('memo_writes',lambda:direct(qs,rc,memo=delta.copy())),
          ('memo_warm',lambda:direct(qs,rc,memo=delta.copy(),prior=prior)),
          ('local',lambda:cache.repair(delta,rc)),
          ('local_recheck',lambda:cache.repair(delta,rc,verify=True)),
          ('local_warm',lambda:cache.repair(delta,warmed))]
    shift=i%len(jobs)
    outputs={};calls={}
    for name,op in jobs[shift:]+jobs[:shift]:
        result,calls[name]=measure(name,op)
        outputs[name]=result
    full=outputs['full']
    local,stats=outputs['local']
    for name,value in outputs.items():
        other=value[0].traces if name.startswith('local') else value
        check(dict(other)==full,'ordered trajectory mismatch')
    restored,nrestore=measure('reverse',lambda:local.repair(rev,rp))
    check(dict(restored[0].traces)==base and nrestore==0,'reverse path')
    check(dict(cache.traces)==base,'immutable cache')
    for k in set(cache.watch)|set(restored[0].watch):
        check(dict(cache.watch.get(k,{}))==dict(restored[0].watch.get(k,{})),'reverse index')
    old_keys=allkeys(base);new_keys=allkeys(full)
    check(nbase==total(base) and ncapture==len(old_keys) and nterm==total(terminal),'native base')
    expected=dict(full=total(full),memo=len(new_keys),memo_writes=len(new_keys-delta.keys()),
        memo_warm=len(new_keys-delta.keys()-prior.keys()),
        local=len(new_keys-delta.keys()-old_keys),
        local_recheck=len(new_keys-(old_keys-delta.keys())),local_warm=len(new_keys-delta.keys()-old_keys-prior.keys()))
    check(expected==calls,'native lower bounds')
    count.update(queries=len(queries),parsed=len(qs),skipped=len(queries)-len(qs),
                 worlds=1,shared_child_keys=total(full)-len(new_keys),
                 parent_reads=total(base),child_reads=total(full),
                 returned_full=total(full),read_zero=int(calls['local']==0),
                 full_zero=int(calls['full']==0),
                 unchanged_positions=0,verified_delta_keys=len(new_keys&delta.keys()),
                 parent_keys_also_child=len((new_keys-delta.keys())&old_keys),
                 missing_after_parent_graph=calls['local_warm'],rollback_replays=1)
    affected=ans=edited=0
    for j,task in queries.items():
        traces=(base.get(j,()),terminal.get(j,()),full.get(j,()))
        for mode,tr in enumerate(traces):
            check(render(task,tr,mode,names,literals)==sealed[j][mode],'sealed endpoint')
        count['sealed_votes_checked']+=3
        if task is None:
            commit(digests[0],None);commit(digests[1],None)
            continue
        before,_,after=traces
        old_y=last(before,task[0]);new_y=last(after,task[0])
        changed=before!=after
        affected+=changed;ans+=old_y!=new_y
        count['parent_complete']+=old_y is not None
        count['child_complete']+=new_y is not None
        count['changed_trace_same_id_or_abstain']+=int(changed and old_y==new_y)
        count['gap_to_answer']+=int(old_y is None and new_y is not None)
        count['answer_to_gap']+=int(old_y is not None and new_y is None)
        count['new_holes']+=int(new_y is None)
        same=sum(e==f for e,f in zip(before,after))
        edited+=len(after)-same
        count['unchanged_positions']+=same
        count['trimmed_positions']+=max(0,len(before)-len(after))
        check(changed==any(e[:2] in delta and delta[e[:2]]!=e[2] for e in before),'exact invalidate')
        x=payload(task,after,cell);y=payload(task,local.traces[j],cell)
        check(x==y,'slot evidence mismatch')
        if new_y is None:
            raw=Q*(x[-1][2]>>14)+(x[-1][3]>>14)
            count['gap_absent' if raw==0 else 'gap_ambiguous']+=1
        commit(digests[0],x);commit(digests[1],y)
    check(affected==stats['affected'] and ans==stats['answer_changes'] and
          edited==stats['semantic_positions_written'],'position minima')
    count.update(changed_traces=affected,answer_changes=ans,rewritten_positions=edited,
                 copied_in_affected=stats['copied_positions'],
                 all_reads_avoided=int(bool(full) and calls['local']==0))
    return base,full

def verify_case(i,case,engine,parent,prior,meter,names,counters,digests):
    en,control,edits,literals,finger,expected=case
    measure=meter.measure
    old,npre=measure('common/parent_preimage',lambda:{k:parent.get(k) for k in edits})
    check(npre==len(edits),'preimage')
    def assign():
        c=mem.Cell(parent)
        for k,y in edits.items():c.assign(k,y)
        return c
    cell,_=measure('common/assign',assign)
    sibling=mem.Cell(parent)
    neighbors,ncheck=measure('common/verify',cell.verify)
    check(ncheck==len(edits) and cell.fingerprint()==finger,'child seal')
    runner.verify_order(parent,edits,cell)
    def log():
        delta={(p,number(x)):number(y) for (x,p),y in edits.items() if y!=old[x,p]}
        rev={(p,number(x)):(None if old[x,p] is None else number(old[x,p])) for x,p in edits if edits[x,p]!=old[x,p]}
        return delta,rev
    (delta,rev),_=measure('common/delta',log)
    counters['common']['same_value_assignments']+=len(edits)-len(delta)
    counters['common'].update(direct=ncheck,neighbors=neighbors,worlds=1,net_changes=len(delta),
        parent_undefined=sum(z is None for z in old.values()),
        child_pages=len(cell.pages),order_checks=1,child_locks=1)
    for tag,q,z in [('english',en,expected[0]),('control',control,expected[1])]:
        before,after=run_arm(i,tag,q,z,parent,cell,meter,prior,delta,rev,names,literals,
                              counters[tag],digests[tag])
        if tag=='control':
            sib,count=measure('common/sibling_control',lambda:direct({k:v for k,v in q.items() if v},reader(sibling)))
            check(before==sib and count==total(before),'sibling isolation')
    def restore():
        check(all(sibling.get(k)==y for k,y in old.items()),'sibling')
        cell.close();sibling.close()
        for retired in (cell,sibling):
            try:retired.get(next(iter(edits)))
            except ValueError:pass
            else:raise ValueError('revocation')
        check(all(parent.get(k)==y for k,y in old.items()),'restoration')
    _,n=measure('common/restore',restore)
    check(n==2*len(old),'restore reads')
    counters['common'].update(revocations=2,restored=len(old))

def main(scripts,source,folder,elf):
    start=time.perf_counter_ns();cpu=time.process_time_ns()
    seal,graph,names,cases=prepare(scripts,source,folder,elf)
    engine=hia.CarryNative(elf)
    check(engine.backend=='hia-direct-native-linux-x86_64','native only')
    meter=Meter(engine)
    parent,_=meter.measure('common/build_parent',lambda:mem.Parent(graph,engine))
    check(parent.start==seal['parent'] and len(parent.pages)==seal['blocks'],'parent identity')
    def preflight():
        catalog={}
        for k,s in graph.items():
            p,x=k[1],number(k[0])
            y=parent.get(k)
            check(y==mem.single(s),'parent read')
            catalog[p,x]=None if y is None else number(y)
        return catalog
    prior,n=meter.measure('common/validate_parent',preflight)
    check(n==len(prior)==len(graph),'base uniqueness')
    counters=defaultdict(Counter)
    sums={k:[sha256(),sha256()] for k in ('english','control')}
    for i,case in enumerate(cases):
        verify_case(i,case,engine,parent,prior,meter,names,counters,sums)
    check(parent.fingerprint()==parent.start,'rollback fingerprint')
    check(engine.calls==sum(v['native'] for v in meter.count.values()),'native accounting')
    for e,k in [('direct','direct'),('neighbors','neighbors'),('new_key','parent_undefined'),('pages','child_pages')]:
        check(seal['stats'][e]==counters['common'][k],'seal count')
    evidence={k:[u.hexdigest() for u in d] for k,d in sums.items()}
    check(all(x==y for x,y in evidence.values()),'ordered proof digests')
    return dict(protocol='original_frozen_mq_local_v1',pin=PIN,source=SOURCE,predictions=PRED,elf=ELF,
        scripts=seal['scripts'],parent=seal['parent'],base=len(graph),ambiguous=sum(len(x)>1 for x in graph.values()),
        pages=len(parent.pages),repair=REPAIR,totals=dict(counters),evidence=evidence,
        measurements=dict(meter.count),engine_calls=engine.calls,backend=engine.backend,
        all_wall_ns=time.perf_counter_ns()-start,all_cpu_ns=time.process_time_ns()-cpu,
        python=platform.python_version(),gpu=False,new_data=False,prior_native_calls=seal['native_calls'])

if __name__=='__main__':
    os.environ['TMPDIR']=str(ROOT)
    tempfile.tempdir=str(ROOT)
    try:
        with redirect_stdout(StringIO()):
            result=main(*map(Path,sys.argv[1:]))
    except Exception as exc:
        trace=exc.__traceback__;lines=[]
        while trace:
            lines.append((Path(trace.tb_frame.f_code.co_filename).name,trace.tb_lineno))
            trace=trace.tb_next
        print(json.dumps(dict(error=type(exc).__name__,locations=lines)),file=sys.stderr)
        raise SystemExit(2) from None
    print(json.dumps(result,sort_keys=True,indent=1))
