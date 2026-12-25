"""One fresh tape, all64 graphs frozen first, five same-epoch arms."""
from fractions import Fraction as F
from pathlib import Path
import ctypes,gzip,hashlib,importlib.util,json,os,platform,resource,struct,sys,time,traceback,zipfile
ROOT=Path(__file__).resolve().parent
C={};OUT=None;MANIFEST=[]
def need(ok,msg):
    if not ok:raise ValueError(msg)
def tick(k,n=1):C[k]=C.get(k,0)+n
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def file_pin(path):
    h=hashlib.sha256();n=0
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b);n+=len(b)
    return {'bytes':n,'sha256':h.hexdigest()}
def jb(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def save(name,raw):
    path=OUT/name;path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    tick('output_bytes',len(raw));need(C['output_bytes']<=268435456,'output cap')
    info={'name':name,**pin(raw)};MANIFEST.append(info);return info
def mod(path,name):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def profile(np):
    from threadpoolctl import threadpool_info
    pools=threadpool_info();need(pools and all(x['num_threads']==1 for x in pools),'single thread BLAS')
    need(ctypes.CDLL(None).fegetround()==0,'round-to-nearest')
    need(float.fromhex('0x1p-1022')*.5==float.fromhex('0x0.8p-1022'),'representative gradual underflow')
    return {'python':sys.version,'numpy':np.__version__,'byteorder':sys.byteorder,'machine':platform.machine(),
            'numpy_core':file_pin(Path(np._core._multiarray_umath.__file__).resolve()),
            'libraries':[{k:x[k] for k in ('user_api','internal_api','num_threads','version','architecture')}|
                         {'image':file_pin(Path(x['filepath']).resolve())} for x in pools],
            'FE_TONEAREST':ctypes.CDLL(None).fegetround()==0}
def compare(v,b):
    ds=[a-b for a,b in zip(v,b)]
    return {'root_delta_exact':str(ds[0]),'root_delta_display':float(ds[0]),
            'negative_states':sum(d<0 for d in ds),'positive_states':sum(d>0 for d in ds),
            'negative_state_indices':[i for i,d in enumerate(ds) if d<0],
            'minimum_delta_display':float(min(ds))}

def main():
    global OUT
    wall,cpu=time.monotonic(),time.process_time();sys.set_int_max_str_digits(50000)
    raw=(ROOT/'PROTOCOL.json').read_bytes();p=json.loads(raw);OUT=Path(p['output']);OUT.mkdir(parents=True,exist_ok=False)
    result={'completed':False,'protocol':pin(raw),'new_training':0,'new_parameter_selection':0,
            'fresh_against_frozen_history':4240,'production_NDU_qualified':False}
    rows=[];summaries=[]
    def budget():need(time.monotonic()-wall<1200,'1200s event wall cap')
    try:
        for path,identity in p['inputs'].items():need(file_pin(path)==identity,'input pin '+path)
        import numpy as np
        expected=json.loads(Path(p['numeric_profile']).read_bytes());need(profile(np)==expected,'frozen numeric epoch')
        interface=mod(p['interfaces'],'fresh_interfaces');core=mod(p['value_core'],'value_core');gate=mod(p['gate_core'],'gate_core')
        I=interface.load_interfaces(np,Path(p['source_root']));known=interface.load_history(I.root)
        parameters={name:gate.load_parameters(Path(path).read_bytes(),C) for name,path in p['parameters'].items()}
        models={name:json.loads(gzip.decompress(Path(path).read_bytes())) for name,path in p['models'].items()}
        save('IDENTITY_BEFORE_ENTROPY.json',jb({'protocol':pin(raw),'runtime':profile(np),'models':{n:p['inputs'][path] for n,path in p['models'].items()},'parameters':{n:p['inputs'][path] for n,path in p['parameters'].items()},'context_counts':I.context_counts,'proposal':I.proposal_identity}))
        need(profile(np)==expected,'profile after context load')
        save('ENTROPY_INTENT.json',jb({'bytes':131072,'allowed_calls':1,'no_redraw':True}));tick('entropy_calls_started')
        tape=os.urandom(131072);tick('entropy_calls_completed');save('ENTROPY_TAPE.bin',tape)
        proposals=[]
        rows,sampling=interface.sample_saved_tape(np,I,tape,known,p['namespace'],proposals.append,budget)
        save('ALL_PROPOSALS.json.gz',gzip.compress(jb(proposals),mtime=0));save('SAMPLING_RECEIPT.json',jb(sampling))
        save('ALL64_PUBLICS_BEFORE_GRAPH_OR_ACTOR.json.gz',gzip.compress(jb(rows),mtime=0))
        build_graphs(np,I,models,rows,core,budget)
        save('ALL64_GRAPHS_BEFORE_ANY_ACTOR.json',jb({'worlds':64,'states':C['graph_states'],'actor_calls':C.get('actor_predict_started',0),'graph_manifest':[r for r in MANIFEST if r['name'].endswith('/INPUTS.json.gz')]}))
        evaluate_worlds(np,I,models,parameters,rows,core,gate,summaries,budget)
        need(profile(np)==expected,'same numeric epoch after all arms')
        result.update(completed=True,aggregate=aggregate(summaries,parameters),value_counts=dict(core.COUNTS),
                      sampling=sampling,context_counts=I.context_counts,all_graphs_frozen_before_actor=True)
        save('ALL_CASE_SUMMARIES.json',jb(summaries))
        existing=[json.loads(line) for line in (I.root/'known_history/NEXT_KNOWN4240.private.jsonl').read_text().splitlines()]
        new=existing+[r['signature'] for i,r in enumerate(rows) if r['signature'] not in {x['signature'] for x in rows[:i]}]
        save('NEXT_KNOWN.private.jsonl',b''.join(jb(s) for s in new));save('NEXT_KNOWN.sha256.bin',b''.join(hashlib.sha256(s.encode()).digest() for s in new))
        result['next_known_unique_count']=len(new)
    except BaseException as e:result['error']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    result.update(counts=dict(C),cpu_seconds_before_result=time.process_time()-cpu,wall_seconds_before_result=time.monotonic()-wall,max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save('OUTPUT_MANIFEST.json',jb(MANIFEST));rr=save('RESULT.json',jb(result));print(json.dumps({'completed':result['completed'],'result':rr,'error':result.get('error')}),flush=True)
    return 0 if result['completed'] else 1

def build_graphs(np,I,models,rows,core,budget):
    policy=I.ctx.NumpyPolicy(models['e6']);tick('law_context_policy_instances')
    ownlaw=I.planning['OwnTableLaw'](policy,I.ctx)
    def njson(x):
        if isinstance(x,np.ndarray):return x.tolist()
        if isinstance(x,np.generic):return x.item()
        raise TypeError(type(x))
    graphs=[]
    for wi,row in enumerate(rows):
        budget();public=row['public']
        state_map=I.planning['enumerate_states'](I.ctx,public,True,5461)
        states=sorted(state_map.values(),key=lambda s:s['tick'])
        keys=[jb(s).decode().strip() for s in states];indices={k:i for i,k in enumerate(keys)}
        need(len(indices)==len(states),'unique full states')
        root=indices[jb(I.ctx.initial(public)).decode().strip()];need(root==0,'initial root0')
        masks=[I.ctx.legal(public,s) for s in states];raw_laws={}
        for name,law in (('learned',ownlaw),('independent',I.ctx.law)):
            oracle=I.ctx.Oracle(public,law,models['e6']['confusion']);tick('oracle_instances');tick('law_graph_calls')
            raw=I.law_graph(I.ctx,public,states,indices,oracle)
            raw_laws[name]=json.loads(json.dumps(raw,default=njson,sort_keys=True,separators=(',',':'),allow_nan=False))
        tick('graph_worlds');tick('graph_states',len(states));need(C['graph_states']<=349504,'state cap')
        world={'public':public,'states':states,'masks':masks,'root':root,'raw_laws':raw_laws}
        info=save('world_'+str(wi).zfill(2)+'/INPUTS.json.gz',gzip.compress(jb(world),mtime=0))
        graphs.append({'world':wi,'split':row['split'],'states':len(states),'pin':info})
        if (wi+1)%16==0:print(json.dumps({'phase':'all_graphs_before_actor','worlds':wi+1,'states':C['graph_states']}),flush=True)
    need(C['graph_worlds']==64 and C.get('actor_predict_started',0)==0,'all graph freeze precedes actor')
    save('GRAPH_SUMMARIES.json',jb(graphs))

def evaluate_worlds(np,I,models,parameters,rows,core,gate,summaries,budget):
    actors={name:I.Actor(model) for name,model in models.items()};tick('actor_instances',len(actors))
    for wi,row in enumerate(rows):
        budget();prefix='world_'+str(wi).zfill(2)+'/'
        world=json.loads(gzip.decompress((OUT/(prefix+'INPUTS.json.gz')).read_bytes()))
        public=world['public'];n=len(world['states'])
        actions={name:bytearray() for name in list(actors)+list(parameters)}
        forwards={name:bytearray() for name in actors};qoutputs={name:bytearray() for name in parameters}
        xoutputs=bytearray();activated={name:0 for name in parameters}
        for si,state in enumerate(world['states']):
            if si%128==0:budget()
            legal=tuple(i for i,v in enumerate(world['masks'][si]) if v);predictions={}
            for name,actor in actors.items():
                tick('actor_predict_started');pred=actor.predict(public,state);tick('actor_predict_completed')
                need(set(pred)=={'q','belief','logit','mass','bank'},'complete original Actor prediction')
                need(len(pred['q'])==6 and len(pred['mass'])==33 and len(pred['bank'])==9,'original output axes')
                words=pred['q']+[pred['belief'],pred['logit']]+pred['mass']+pred['bank']
                need(all(np.isfinite(v) for v in words),'finite original forward')
                f=struct.pack('<50d',*words);forwards[name].extend(f)
                actions[name].append(gate.first_legal(f[:48],legal,C));predictions[name]=pred
            pred=predictions['e6'];pub=I.ctx.ns['public_features'](public,state)
            x85=np.r_[pub,pred['mass'],pred['bank']].astype('<f8').tobytes();need(len(x85)==680,'original85 input')
            xoutputs.extend(x85);parent_q=struct.pack('<6d',*pred['q'])
            for name,(direction,alpha) in parameters.items():
                q,z,trace=gate.forward(direction,alpha,x85,parent_q,C)
                actions[name].append(gate.first_legal(q,legal,C));qoutputs[name].extend(q);activated[name]+=int(z>0)
        need(C['actor_predict_completed']<=699008,'Actor cap')
        save(prefix+'E6_X85.f64le.gz',gzip.compress(bytes(xoutputs),mtime=0))
        for name,data in forwards.items():save(prefix+name+'_FORWARD50.f64le.gz',gzip.compress(bytes(data),mtime=0))
        for name,data in qoutputs.items():save(prefix+name+'_Q6.f64le.gz',gzip.compress(bytes(data),mtime=0))
        for name,data in actions.items():save(prefix+name+'_ACTIONS.u8',bytes(data))
        changes={name:{i for i,(a,b) in enumerate(zip(actions[name],actions['e6'])) if a!=b} for name in parameters}
        summary={'world':wi,'split':row['split'],'slot':row['slot'],'signature':row['signature'],'states':n,'arms':{},'baseline':{}}
        for name in parameters:summary['arms'][name]={'changed_actions':len(changes[name]),'changed_state_indices':sorted(changes[name]),'activated_states':activated[name],'laws':{}}
        for lawname in ('independent','learned'):
            law=core.parse_law(world['raw_laws'][lawname],world['states'],world['masks']);values={};details={}
            for name,policy in actions.items():
                v,hit,calls,cont=core.evaluate_policy(law,policy,changes.get(name,set()))
                values[name]=v;details[name]=(hit,calls)
                save(prefix+name+'_'+lawname+'_VALUES.json.gz',gzip.compress(jb({'values_exact':list(map(str,v))}),mtime=0))
            summary['baseline'][lawname]={name:{'root_value_exact':str(values[name][0]),'root_value_display':float(values[name][0]),'expected_calls_exact':str(details[name][1][0])} for name in actors}
            for name in parameters:
                hit,calls=details[name];delta=values[name][0]-values['e6'][0]
                summary['arms'][name]['laws'][lawname]={'root_value_exact':str(values[name][0]),
                    'first_hit_changed_exact':str(hit[0]),'first_hit_changed_display':float(hit[0]),
                    'expected_calls_exact':str(calls[0]),'expected_calls_display':float(calls[0]),
                    'break_even_per_call_exact':str(delta/calls[0]),'break_even_per_call_display':float(delta/calls[0]),
                    'comparisons':{baseline:compare(values[name],values[baseline]) for baseline in actors}}
        summaries.append(summary);save(prefix+'SUMMARY.json',jb(summary));tick('evaluated_worlds')
        if (wi+1)%8==0:print(json.dumps({'phase':'five_arm_evaluation','worlds':wi+1,'actor_calls':C['actor_predict_completed']}),flush=True)
    need(C['evaluated_worlds']==64,'all64 evaluation')

def aggregate(summaries,parameters):
    result={}
    for name in parameters:
        result[name]={}
        for split in ('all','iid','ood'):
            selected=[r for r in summaries if split=='all' or r['split']==split];n=len(selected)
            report={'worlds':n,'changed_actions':sum(r['arms'][name]['changed_actions'] for r in selected),'laws':{}}
            for lawname in ('independent','learned'):
                report['laws'][lawname]={}
                for baseline in ('e6','r3'):
                    cs=[r['arms'][name]['laws'][lawname]['comparisons'][baseline] for r in selected]
                    ds=[F(c['root_delta_exact']) for c in cs];mean=sum(ds,F(0))/n
                    report['laws'][lawname][baseline]={'negative_states':sum(c['negative_states'] for c in cs),
                        'positive_states':sum(c['positive_states'] for c in cs),'negative_roots':sum(x<0 for x in ds),
                        'positive_roots':sum(x>0 for x in ds),'zero_roots':sum(x==0 for x in ds),
                        'mean_root_delta_exact':str(mean),'mean_root_delta_display':float(mean),
                        'worst_root_delta_display':float(min(ds)),
                        'all_state_nonregression':all(c['negative_states']==0 for c in cs)}
                rr=[r['arms'][name]['laws'][lawname] for r in selected]
                gain=sum((F(r['comparisons']['e6']['root_delta_exact']) for r in rr),F(0))
                calls=sum((F(r['expected_calls_exact']) for r in rr),F(0))
                report['laws'][lawname]['cost']={'mean_calls':float(calls/n),
                    'equal_mixture_break_even_per_call_exact':str(gain/calls),
                    'equal_mixture_break_even_per_call_display':float(gain/calls),
                    'all_root_break_even_per_call_display':min(r['break_even_per_call_display'] for r in rr)}
            result[name][split]=report
        result[name]['fresh_gate_vs_e6']=all(result[name]['all']['laws'][l]['e6']['all_state_nonregression']
            and result[name]['all']['laws'][l]['e6']['positive_roots']>0 for l in ('independent','learned'))
    return result

if __name__=='__main__':raise SystemExit(main())
