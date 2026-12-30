"""TRAIN only. Verify tables, run closed-loop comparisons, emit anonymous aggregates."""
import sys,os,hashlib,json
from pathlib import Path
from collections import Counter
os.environ.update(OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import semantic_port as p
from semantic_port import require,sha
def check_tables(ref):
    require(tuple(map(tuple,p.params['coords']))==world_coords.OPS,'coordinate rows')
    require(all(bind.G[n]==v for n,v in ref.bind.items()),'secondary lookup')
    stream=p.Port('gate',3)
    expect=[*map(lambda n:ref.base[n.split('.')[1]],p.names[:7]),
            *map(lambda n:ref.bind[n.split('.')[1]],p.names[7:12]),*ref.admit]
    flips=[]
    groups={'all':(Counter(),[]),'constant':(Counter(),[]),'causal_mask':(Counter(),[])}
    for m in range(4096):
        y=stream.step([m%64,m//64,0,0])
        row=y[316:342]
        require(row[:14]==[v[m]for v in expect],'worker table')
        raw=[sum(q for i,q in enumerate(w)if m&(1<<i))for w in p.params['scores'].values()]
        b,c,h=raw[21:24]
        bias=p.params['selector_bias']
        raw[23]+=bias
        require(row==raw,'all columns')
        gate=row[23]>0
        route=c if gate else b
        wrong=c if h>0 else b
        twice=c if row[23]+bias>0 else b
        if (b>0)!=(route>0):flips.append(m)
        for n,(r,bits)in groups.items():
            if n!='all'and m<2048:continue
            if n=='causal_mask'and m&(16+128+1024):continue
            r.update(addresses=1,raw=int(h>0),eligible=int(gate),changed_eligibility=int((h>0)!=gate),
                     double_bias_vote=int((twice>0)!=(route>0)),wrong_route_score=int(wrong!=route),wrong_route_vote=int((wrong>0)!=(route>0)),
                     original_score_change=int(route!=b),original_vote_change=int((route>0)!=(b>0)))
            bits.append(int(route>0))
    for r,bits in groups.values():
        r['vote_sha']=sha(bytes(sum(x<<j for j,x in enumerate(bits[k:k+8]))for k in range(0,len(bits),8)))
    require(flips==[2093,2156,2158],'process_six route')
    return dict(calls=4096,route_flips=flips,worker_checks=4096*14,column_checks=4096*26,included_selector_bias=p.params['selector_bias'],
                selector={k:v[0]for k,v in groups.items()})
def digest(q):return sha(metric.encode(q))
def visit(row,gold,cmd):
    if cmd is None:return dict(joint=0,clear=0,collision=0)
    return metric.visit(row,gold,cmd)
def advance(board,cmd):
    return board if cmd is None else metric.nextboard(board,cmd)
def rollout(world,cmds):
    if None not in cmds:return metric.rollout(world,cmds)
    b=world['initial'];n=hit=collision=0
    for step,cmd in zip(world['steps'],cmds,strict=True):
        obs=dict(step['rows'][0],board=b)
        r=visit(obs,step['gold'],cmd)
        n+=1;hit+=r['joint'];collision+=r['collision']
        b=advance(b,cmd)
    import math
    gap=[math.dist(x,y)/obs['side']for x,y in zip(b,step['after'],strict=True)]
    return dict(worlds=1,actions=n,source_target=hit,all_steps=int(hit==n),
                final_all=int(max(gap)<=1),objects=len(gap),object_hits=sum(x<=1 for x in gap),
                sum_object_l2=sum(gap),collision=collision)
def pairs(seq,xs,ys):
    c=Counter()
    for world,xa,ya in zip(seq,xs,ys,strict=True):
        a=b=world['initial'];different=False
        for step,x,y in zip(world['steps'],xa,ya,strict=True):
            row=step['rows'][0]
            r=visit(dict(row,board=a),step['gold'],x)
            s=visit(dict(row,board=b),step['gold'],y)
            for k in ('joint','clear','collision'):
                c[k+'_plus']+=s[k]>r[k]
                c[k+'_minus']+=s[k]<r[k]
            c['changed_actions']+=x!=y
            c['changed_slots']+= y is not None and x[0]!=y[0]
            c['changed_points']+= y is not None and x[1:]!=y[1:]
            c['changed_on_equal_board']+=a==b and x!=y
            d=a!=b
            a=advance(a,x);b=advance(b,y)
            c['board_different_after']+=a!=b
            c['board_rejoin']+=d and a==b
            different|=x!=y
        c['different_worlds']+=different
        c['different_final']+=a!=b
        j=rollout(world,xa)['final_all']
        k=rollout(world,ya)['final_all']
        c['final_plus']+=k>j
        c['final_minus']+=k<j
    return c

def run(seq,model,arm):
    native=hasattr(model,'port')
    total=Counter();refusals=Counter()
    calls=[];traces=[];boards=hashlib.sha256()
    for world in seq:
        require(world['complete'],'world')
        b=world['initial'];path=[];n=[]
        if native:model.port.reset()
        for step in world['steps']:
            obs=dict(step['rows'][0],board=b)
            j=model.port.j if native else 0
            try:
                a=model.act(obs,arm)[arm]
            except ValueError as exc:
                cause=str(exc)
                if not native or cause not in ('no representable legal endpoint','signed'):raise
                refusals[cause]+=1
                a=None
            k=model.port.j-j if native else 0
            if native and a is not None:require(k>=4+int(arm=='initial'),'missing frame')
            n.append(k)
            path.append(a)
            b=advance(b,a)
            boards.update(metric.encode(b))
        traces.append(path);calls.append(n)
    for world,cmds in zip(seq,traces,strict=True):
        total.update(rollout(world,cmds))
    total['sum_object_l2']=round(total['sum_object_l2'],9)
    flat=[x for z in calls for x in z]
    stats=dict(metrics=total,actions_sha=digest(traces),boards_sha=boards.hexdigest(),
           native_frames=sum(flat),frames_per_action=Counter(flat),per_step_frames_sha=digest(calls))
    if native:
        q=model.port
        count=len(flat)-sum(refusals.values())
        stats.update(refusals=refusals,executed=count)
        require(sum(q.names.values())==sum(flat),'frame count')
        require(sum(c for k,c in q.names.items()if k.startswith('coord.'))==3*count,'three axes')
        require(q.names['write.1']==count and q.names['write.0']==count*int(arm=='initial'),'writes')
        require(q.audit['word_mismatch_gate']==q.audit['word_mismatch_P']==0,'protected')
        stats.update(consumed=q.names,port=q.audit,reused_triplets=model.reused,
                     unused_write_1=int(arm=='initial')*count,lane_steps=200*sum(flat))
    return stats,traces

def main(root,training,so,bank):
    global worker,metric,bind,world_coords
    base=Path(root).resolve()
    pins=json.loads((HERE/'semantic_pins.json').read_bytes())
    for k,v in pins.items():
        require(sha((base/k).read_bytes())==v,'code '+k)
    sys.path.insert(0,str(base/'results/blocks'))
    import world_worker as worker,world_metric as metric,world_refine as refine,world_bind as bind,world_coords
    p.init(so,bank)
    Native=p.model_factory(worker,refine)
    ref=worker.Model()
    out=dict(commit='1cfb19cc19b1c4e454736cb8357830640d89dfd9',native=p.ELF,bank=p.BANK,
             pins=digest(pins),grid=check_tables(ref),worlds=Counter(),arms={},comparison={})
    seq=[]
    for g in ('MNIST','Random','Version2'):
        group=list(metric.group_rows(Path(training),g,'train'))
        out['worlds'][g]=len(group)
        seq.extend(group)
    out['steps']=sum(len(z['steps'])for z in seq)
    require((len(seq),out['steps'])==(168,2592),'scope')
    # Warm up the parent parser and numpy using a synthetic visible request.
    ref.act(dict(board=[[0.,.1,0.],[.5,.1,.5]],side=.1524,text='Move 1 above 2.',decoration='digit'),'initial')
    def no_io(event,args):
        if event in ('open','os.listdir','os.scandir','subprocess.Popen','os.system','socket.connect'):
            raise RuntimeError('IO during inference')
    sys.addaudithook(no_io)
    for arm in ('initial','edited'):
        summary,baseline=run(seq,ref,arm)
        out['arms'][arm+'_worker']=summary
        if arm=='initial':first=baseline
        else:out['edit_vs_initial']=pairs(seq,first,baseline)
        for head,d in [('B',0),('B',1),('A',2),('gate',3),('B',2),('A',3),('B',3)]:
            tag=arm+'_'+head+str(d)
            z,tr=run(seq,Native(head,d),arm)
            out['arms'][tag]=z
            if (head,d)in [('B',0),('B',1),('A',2),('gate',3)]:
                require(tr==baseline and z['boards_sha']==summary['boards_sha'],'protected identity')
            if tr!=baseline:out['comparison'][tag]=pairs(seq,baseline,tr)
    print(json.dumps(out,sort_keys=True,separators=(',',':')))
if __name__=='__main__':main(*sys.argv[1:])
