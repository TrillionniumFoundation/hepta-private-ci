"""Same fixture and scheduling barriers as P469. The runner never relays peer data."""
from collections import defaultdict,deque
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'work469'
PINS={'run469.py':'d0ab3f835ed226b3b193df6a52d0e1b84f12e48a7f2080e95f9e8649a4c96bc4',
      'peer469.py':'de691fedebf104f526121e9743a6ac429e36e90342c560af3836fb1c904791b7',
      'results469.json':'0c8d2f54e0e72cbfc066b010ae4f649d29c0643dd1c14dd93a863e302bb1f5e7'}

def check(v,name):
    if not v:raise ValueError(name)
for filename,d in PINS.items():
    check(hashlib.sha256((OLD/filename).read_bytes()).hexdigest()==d,filename)
base=runpy.run_path(str(OLD/'run469.py'))
stored=json.loads((OLD/'results469.json').read_bytes())
EDGES,NODES,sha,u16,u32,initialize=(base[t] for t in ['EDGES','NODES','sha','u16','u32','initialize'])
BACKBONE=(5,6,7)
BATCHES={1:('range',8,[6,7]),3:('finish',8,[i for i in range(12) if i not in [6,7]]),
         13:('after_exit',9,list(range(12))),25:('repair',2,base['placements']()[1]),33:('after_repair',10,list(range(12)))}

class Harness(base['Harness']):
    def start(self,mode):
        for n,edges in self.links.items():
            args=[str(n),mode]
            fds=[]
            for other,s in edges.items():
                fds.append(s.fileno())
                args.append(f'{other}:{s.fileno()}:{int(other in BACKBONE and n in BACKBONE)}')
            wd=Path(self.workspace)/str(n)
            wd.mkdir()
            self.peers[n]=subprocess.Popen([sys.executable,'-ISBO',str(HERE/'peer475.py'),*args],
              stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,pass_fds=fds,cwd=wd,env={})
            for s in edges.values():s.close()
        check(len({p.pid for p in self.peers.values()})==10,'child count')

def links():
    return {n:sorted(v for edge in EDGES if n in edge for v in edge if v!=n) for n in NODES}

def shortest(graph,source,owners):
    # No routing code imported from the peers. Check all reachable routes by BFS.
    seen={source};todo=deque([[source]])
    while todo:
        path=todo.popleft()
        if path[-1] in owners:return path
        for other in graph[path[-1]]:
            if other not in seen:
                seen.add(other)
                todo.append(path+[other])
    raise ValueError('coverage')

def audit(receipts,parts,assigned,parallel):
    streams={};events={}; actual_plans={}
    for n,receipt in receipts.items():
        for port,h in receipt['streams'].items():
            streams[port[0],n,int(port[1:])]=h
        for direction,other,op,q,b in receipt['events']:
            events.setdefault((direction,n,other),[]).append([op,q,b])
        for q,owners,masks in receipt['batches']:
            check(q not in actual_plans,'one planning point')
            actual_plans[q]=(n,owners,masks)
    check(actual_plans.keys()==BATCHES.keys(),'all requests')
    by_type=defaultdict(lambda:[0,0,0])
    by_stage=defaultdict(lambda:[0,0,0])
    by_edge=defaultdict(lambda:[0,0,0])
    sent=defaultdict(list);hashes=defaultdict(hashlib.sha256)
    def add(a,b,op,q,data=b'',body=0):
        raw=u32(3+len(data))+op.encode()+u16(q)+data
        sent[a,b].append([op,q,len(raw)])
        hashes[a,b].update(raw)
        for table,name in ((by_type,op),(by_stage,phase),(by_edge,f'{a}>{b}')):
            table[name][0]+=1;table[name][1]+=len(raw);table[name][2]+=body
    def paired(a,b,op,q,data):
        add(a,b,op,q,data)
        add(b,a,'K',q)
    def register(n):
        active[n]=assigned[1 if n==2 else n].copy()
        data=bytes([n,1])+b''.join(sha(parts[i]) for i in active[n])
        hub=graph[n][0]
        paired(n,hub,'A',64000+n,data)
        for v in BACKBONE:
            if v!=hub:paired(hub,v,'A',64000+n,data)
    def retire(n,q):
        if n in active:
            active.pop(n)
            hub=graph[n][0]
            for v in BACKBONE:
                if v!=hub:paired(hub,v,'W',q,bytes([n,1]))
        for v in graph.pop(n):
            paired(n,v,'X',q,b'')
            graph[v].remove(n)
    def response(a,b,q,indexes):
        add(a,b,'D',q,b''.join(u16(len(parts[i]))+parts[i] for i in indexes),sum(len(parts[i]) for i in indexes))
    graph=links()
    active={}
    phase='announce'
    for n in (1,3,4):register(n)
    plans={};bound=0
    for q,(job,reader,indexes) in BATCHES.items():
        if job=='after_exit':
            phase='retire'
            retire(1,65535)
        if job=='after_repair':
            phase='publish_repair'
            register(2)
        phase=job
        hub,owners,masks=actual_plans[q]
        check(hub==graph[reader][0] and sorted(active)==owners,'live set')
        check(len(masks)==len({row[0] for row in masks})==2,'two independent branches')
        add(reader,hub,'B',q,b''.join(sha(parts[i]) for i in indexes))
        detailed=[];got=[]
        for n,epoch,mask in masks:
            check(n in active and epoch==1 and 0<mask<1<<len(active[n]),'slot mask')
            selected=[item for j,item in enumerate(active[n]) if mask&(1<<j)]
            path=shortest(graph,reader,{n})
            for i in selected:
                choices={slot for slot,data in active.items() if i in data}
                optimum=shortest(graph,reader,choices)
                check(len(optimum)==len(path),'nearest eligible owner')
                bound+=len(parts[i])*(len(optimum)-1)
            detailed.append([path,mask,selected])
            got.extend(selected)
            for a,b in zip(path[1:],path[2:]):
                add(a,b,'G',q,bytes([n,epoch,mask]))
                if parallel:
                    add(b,a,'Y',q)
                    add(a,b,'T',q)
                response(b,a,q,selected)
        check(sorted(got)==sorted(indexes),'no duplicates or omissions')
        response(hub,reader,q,indexes)
        flow=[e for e in receipts[hub]['events'] if e[3]==q and e[1]!=reader]
        actual=''.join(e[2] for e in flow)
        check(actual==('GGYYTTDD' if parallel else 'GDGD'),'dispatch order')
        plans[job]=dict(reader=reader,known_owners=owners,paths_masks_pieces=detailed,dispatch=actual)
    phase='shutdown'
    for n in list(graph):retire(n,0)
    check(len(events)==len(streams)==4*len(EDGES) and len(hashes)==2*len(EDGES),'coverage')
    for (a,b),expected in sent.items():
        check(expected==events['>',a,b]==events['<',b,a],'trace')
        check(hashes[a,b].hexdigest()==streams['>',a,b]==streams['<',b,a],'exact flow')
    totals=[sum(s[i] for s in by_stage.values()) for i in range(3)]
    check(totals[2]==bound,'minimum body')
    return dict(by_stage=by_stage,by_type=by_type,by_edge=by_edge,totals=totals,control_B=totals[1]-bound,
                shortest_hop_body_B=bound,batches=plans,wire_sha256={f'{a}>{b}':h.hexdigest() for (a,b),h in hashes.items()})

def run(mode):
    spec,wire,bodies,parts=base['fixture'](HERE.parent/'work449/vector449.json')
    assigned=base['placements']()
    pin=bytes.fromhex(spec['commitment_sha512'])
    delivered={}
    with tempfile.TemporaryDirectory(prefix='.session-',dir=HERE) as wd:
        group=Harness(wd)
        try:
            group.start(mode)
            for n in [5,6,7,1,2,3,4,8,9,10]:
                info=group.command(n,initialize(n,assigned,parts,pin,wire))
                check(info==dict(neighbors=sorted(group.links[n]),holdings=len(assigned[n]),map_entries=4 if n>=8 else 0,repair_count=8 if n==2 else 0),'bootstrap')
            for q,(job,n,indexes) in BATCHES.items():
                if job=='after_exit':group.leave(1,65535)
                op=b'P' if q==1 else b'R' if q==25 else b'F'
                extra=b'\x08base.bin'+u32(16378)+u32(13) if q==1 else b''
                info=group.command(n,op+u16(q)+extra)
                check(info.pop('fetched')==[sha(parts[i]).hex() for i in indexes],'receipt order')
                delivered[job]=sum(len(parts[i]) for i in indexes)
                if op==b'P':check(info==stored['base_range'],'identical slice')
                if op==b'F':check(info==stored['checked_full_result'],'roots, files and independent scans')
                if op==b'R':check(info['holdings']==sorted(sha(parts[i]).hex() for i in indexes),'repaired inventory')
            for n in NODES:
                if n!=1:group.leave(n,0)
            result=audit(group.receipts,parts,assigned,mode=='paired')
            result.update(control_pipes=group.ctl,delivery_B=delivered,clean_processes=len(group.receipts))
        finally:
            group.close()
    check(delivered==stored['delivery_B'] and group.ctl['I']==stored['control_pipes']['I'],'matching condition')
    return result

def comparison(old,serial,paired):
    def score(t):
        return dict(frames=t[0],peer_B=t[1],body_B=t[2],control_B=t[1]-t[2])
    ref=score(old['peer_wire']['total'])
    pipe=sum(v[1]+v[2] for v in old['control_pipes'].values())
    def estimate(new):
        metrics=score(new['totals'])
        overhead=sum(v[1]+v[2] for v in new['control_pipes'].values())
        check(new['shortest_hop_body_B']==1163301,'forecast minimum')
        return dict(measured=metrics,saved_vs_baseline={k:ref[k]-metrics[k] for k in ref},
                    out_of_band_pipe_B=overhead,net_reduction_including_pipes_B=ref['peer_B']+pipe-metrics['peer_B']-overhead)
    check(serial['by_type']['D']==paired['by_type']['D'],'same forwarding')
    return dict(reference=ref,reference_pipe_B=pipe,serial=estimate(serial),paired=estimate(paired),
         preregistered_control_B=[5514,5738],observed_minus_forecast_B=[serial['control_B']-5514,paired['control_B']-5738],
         paired_extra_B=paired['totals'][1]-serial['totals'][1],end_to_end_B=sum(old['delivery_B'].values()))

def baseline():
    # Unchanged copies run only in this new scratch directory. P469 remains read-only.
    with tempfile.TemporaryDirectory(prefix='.reference-',dir=HERE) as wd:
        for filename in ['peer469.py','run469.py']:
            copy=Path(wd)/filename
            copy.write_bytes((OLD/filename).read_bytes())
            check(hashlib.sha256(copy.read_bytes()).hexdigest()==PINS[filename],'baseline copy')
        raw=subprocess.check_output([sys.executable,'-ISBO',str(Path(wd)/'run469.py'),
            str(HERE.parent/'work449/vector449.json')],cwd=wd,env={},timeout=30)
        check(hashlib.sha256(raw).hexdigest()==PINS['results469.json'],'exact baseline replay')
        return json.loads(raw)

def cumulative(old,new):
    data=[]
    before=after=0
    for phase in ['announce','range','finish','retire','after_exit','repair','publish_repair','after_repair','shutdown']:
        before+=old['peer_wire']['by_stage'].get(phase,[0,0])[1]
        after+=new['by_stage'][phase][1]
        data.append([phase,before,after,before-after])
    return data

def main():
    old=baseline()
    serial=run('serial')
    paired=run('paired')
    print(json.dumps(dict(source_pins=PINS,fixture_pin=stored['vector_sha256'],columns=['frames','peer_B','body_B'],
       comparison=comparison(old,serial,paired),baseline_reexecuted_here=True,serial=serial,paired=paired,
       cumulative_columns=['phase','baseline_B','new_B','saved_B'],cumulative_serial=cumulative(old,serial),cumulative_paired=cumulative(old,paired),
       checked_full=stored['checked_full_result'],checked_range=stored['base_range']),sort_keys=True,indent=2))
if __name__=='__main__':main()
