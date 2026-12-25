"""Fixed policies from pinned allowed inputs; no evaluation law."""
from pathlib import Path
import ctypes,gzip,json,os,struct,sys,time,traceback,sysconfig
import numpy as np
import allowed_context,robust_interval,exact_graph
import value_core as core
from event_io import Writer,need,pin,read,json_read,jb

ARMS=('e6','r3','point_A','robust_A','terminal_B','joint_C')

def first_legal(q,mask):
    valid=[i for i,good in enumerate(mask) if good]
    need(valid and all(np.isfinite(q[i]) for i in valid),'finite legal Q')
    best=valid[0]
    for i in valid[1:]:
        if q[i]>q[best]:best=i
    return best

def main(root):
    started,cpu=time.monotonic(),time.process_time();root=Path(root).resolve()
    manifest_raw=read(root/'CANDIDATE_INPUT_MANIFEST.json');manifest=json.loads(manifest_raw)
    out=Writer(root/'candidate')
    result=dict(completed=False,input_manifest=pin(manifest_raw),actor_calls=0,
        training_steps=0,teacher_labels=0,max_dp=0,worlds=0,states=0,
        interval_calls=0,interval_cache_hits=0,interval_dot_calls=0)
    opened=set();open_events=[];permitted={str((root/name).resolve()) for name in manifest['inputs']}
    permitted.add(str(root/'CANDIDATE_INPUT_MANIFEST.json'))
    dependencies=tuple(manifest['dependency_read_directories'])
    need(dependencies==(str(Path(sysconfig.get_path('stdlib')).resolve()),str(Path(np.__file__).resolve().parent)),
         'frozen stdlib/NumPy read directories')
    def audit(event,args):
        if event!='open':return
        mode=args[1] or '';flags=args[2] if len(args)>2 else 0
        writing=any(c in str(mode) for c in 'wax+') or bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT))
        if isinstance(args[0],int):
            open_events.append(dict(fd=args[0],writing=writing))
            need(writing and args[0] in (1,2),'unexpected file-descriptor open');return
        path=str(Path(args[0]).resolve())
        dependency=any(path.startswith(p+'/') for p in dependencies)
        declared=path in permitted
        allowed=path.startswith(str(out.root)+'/') if writing else declared or dependency
        open_events.append(dict(path=path,writing=writing,declared_input=declared,dependency=dependency,allowed=allowed))
        need(allowed,'undeclared candidate open: '+path)
        if not writing:opened.add(path)
    sys.addaudithook(audit)
    try:
        need(ctypes.CDLL(None).fegetround()==0,'binary64 nearest-even')
        need(float.fromhex('0x1p-1022')*.5==float.fromhex('0x0.8p-1022'),'gradual underflow representative')
        for name,identity in manifest['inputs'].items():read(root/name,identity)
        interfaces=allowed_context.load_allowed(root/'pinned')
        model=json_read(root/'allowed/e6.json.gz')
        interval=robust_interval.IntervalBoundModel(model)
        out.json('NUMERICAL_BOUNDS.json',interval.numeric_bounds)
        for case in manifest['cases']:
            start_cpu=time.process_time();prefix=case['output_name']+'/'
            world=json_read(root/case['world']);n=len(world['states'])
            need(n==case['states'] and n<=5461,'complete allowed state count')
            fwd={a:np.frombuffer(gzip.decompress(read(root/case['forward'][a])),dtype='<f8').reshape(n,50) for a in ('e6','r3')}
            parent={a:read(root/case['actions'][a]) for a in ('e6','r3')}
            need(all(len(x)==n for x in parent.values()),'complete parent actions')
            for a in ('e6','r3'):
                need(bytes(first_legal(row[:6],mask) for row,mask in zip(fwd[a],world['masks']))==parent[a],'saved action identity '+a)
            policies={a:bytearray(parent[a]) for a in ('e6','r3')}
            policies.update({a:bytearray() for a in ('point_A','robust_A','terminal_B')})
            intervals,b_scores={},bytearray();interval.start_world(world['public'])
            row_cpu=time.process_time()
            for i,(state,mask) in enumerate(zip(world['states'],world['masks'])):
                p=float(fwd['e6'][i,48]);old=parent['e6'][i]
                need(np.isfinite(p) and 0<=p<=1,'bank7 domain')
                point=(5 if p>.5 else 4) if old in (4,5) else old
                if old in (4,5):need(mask[4] and mask[5],'legal terminal pair')
                robust,bound=interval.action(state,mask,old,p)
                q=[float(x) for x in fwd['e6'][i,:6]];twice=2.*p;q[4],q[5]=1.-twice,twice-1.
                policies['point_A'].append(point);policies['robust_A'].append(robust)
                policies['terminal_B'].append(first_legal(q,mask));b_scores.extend(struct.pack('<6d',*q))
                if bound is not None:intervals[str(i)]={k:(v if isinstance(v,int) else str(v)) for k,v in bound.items()}
            readout_cpu=time.process_time()-row_cpu
            graph_cpu=time.process_time();graph=allowed_context.own_graph(interfaces,model,world)
            own_graph_cpu=time.process_time()-graph_cpu
            law=core.parse_law(graph,world['states'],world['masks']);plan_cpu=time.process_time()
            policies['joint_C'],optimal=exact_graph.max_dp(law)
            planner_cpu=time.process_time()-plan_cpu;result['max_dp']+=1
            out.json(prefix+'C_RAW_OWN_GRAPH.json.gz',graph)
            optimal.update(schema='hepta-own-legacy-graph-exact-maxdp-v1',
                raw_graph_sha256=pin(jb(graph))['sha256'],
                normalization='each stored F64 continuation row normalized exactly as Fraction; terminal reward words unchanged')
            out.json(prefix+'C_OPTIMAL.json.gz',optimal);out.json(prefix+'ALLOWED_WORLD.json.gz',world)
            out.json(prefix+'ROBUST_INTERVALS.json.gz',intervals)
            out.save(prefix+'terminal_B_Q6.f64le.gz',gzip.compress(bytes(b_scores),mtime=0))
            for name in ARMS:out.save(prefix+name+'_ACTIONS.u8',bytes(policies[name]))
            summary=dict(case_id=case['case_id'],output_name=case['output_name'],states=n,
                changed_actions={a:sum(x!=y for x,y in zip(policies[a],parent['e6'])) for a in ARMS},
                interval_numeric_bounds=interval.world_numeric_bounds,
                topology='public initial+legal+successor exhaustive failure/0/1 completion support; all stored states matched',
                candidate_readout_cpu_seconds=readout_cpu,own_graph_cpu_seconds=own_graph_cpu,
                max_dp_cpu_seconds=planner_cpu,case_cpu_seconds=time.process_time()-start_cpu)
            out.json(prefix+'CONSTRUCTION.json',summary)
            result['worlds']+=1;result['states']+=n
            if result['worlds']%25==0:print(json.dumps(dict(phase='construct',worlds=result['worlds'])),flush=True)
        result.update(completed=True,interval_calls=interval.interval_calls,
            interval_cache_hits=interval.cache_hits,interval_dot_calls=interval.dot_calls,
            source_definitions=interfaces.source_pins,arithmetic_audit=interfaces.arithmetic_audit)
    except BaseException as exc:
        result['error']=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    if 'interval' in locals():
        result.update(interval_calls=interval.interval_calls,interval_cache_hits=interval.cache_hits,
                      interval_dot_calls=interval.dot_calls)
    if 'interfaces' in locals():result['arithmetic_audit']=interfaces.arithmetic_audit
    result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,
        opened_read_files=sorted(opened),allowed_dependency_directories=dependencies,
        python_open_events_before_result=open_events.copy(),output_bytes_before_result=out.bytes)
    out.json('RESULT.json',result);out.finish()
    print(json.dumps({k:result[k] for k in ('completed','worlds','states','max_dp','cpu_seconds','wall_seconds')},sort_keys=True),flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':
    sys.set_int_max_str_digits(50000)
    raise SystemExit(main(sys.argv[1]))
