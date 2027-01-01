"""Frozen241 historical replay in one explicitly pinned numerical epoch.

No random world generation, fitting, parameter selection, or law regeneration.
Full E6/R3 Actors run once per saved state; three fixed gates share that E6 output.
"""
from fractions import Fraction as F
from pathlib import Path
import ctypes,gzip,hashlib,importlib.util,json,os,platform,resource,struct,sys,time,traceback,zipfile

def need(ok, message):
    if not ok: raise ValueError(message)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def file_pin(path):
    h=hashlib.sha256();n=0
    with Path(path).open('rb') as stream:
        for raw in iter(lambda:stream.read(1048576),b''):h.update(raw);n+=len(raw)
    return {"bytes":n,"sha256":h.hexdigest()}

def jb(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

THREADS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')

def profile(np):
    need(all(os.environ.get(k)=='1' for k in THREADS),'all numerical thread variables fixed1')
    libraries=sorted({line.split()[-1] for line in Path('/proc/self/maps').read_text().splitlines()
        if '/' in line and any(t in line for t in ('libblas','liblapack','openblas','libm.so','libgomp','libgfortran','libquadmath'))})
    providers=[]
    for path in libraries:
        if 'libopenblas' not in Path(path).name:continue
        lib=ctypes.CDLL(path)
        threads=lib.openblas_get_num_threads;threads.restype=ctypes.c_int
        config=lib.openblas_get_config;config.restype=ctypes.c_char_p
        core=lib.openblas_get_corename;core.restype=ctypes.c_char_p
        providers.append({'path':path,'num_threads':threads(),'config':config().decode(),'core':core().decode()})
    need(providers and all(x['num_threads']==1 for x in providers),'actual loaded OpenBLAS one thread')
    rounding=ctypes.CDLL(None).fegetround();need(rounding==0,'FE_TONEAREST')
    gradual=float.fromhex('0x1p-1022')*.5==float.fromhex('0x0.8p-1022');need(gradual,'gradual-underflow representative')
    return {'python':sys.version,'executable':file_pin(Path(sys.executable).resolve()),
        'numpy':np.__version__,'numpy_core':file_pin(Path(np._core._multiarray_umath.__file__).resolve()),
        'byteorder':sys.byteorder,'machine':platform.machine(),'loaded_libraries':{p:file_pin(p) for p in libraries},
        'openblas':providers,'thread_environment':{k:os.environ[k] for k in THREADS},
        'FE_TONEAREST':True,'gradual_underflow_representative':gradual}

class Reader:
    def __init__(self):self.archives={}
    def raw(self, ref):
        path=ref['path']
        if ref.get('entry'):
            if path not in self.archives:self.archives[path]=zipfile.ZipFile(path)
            raw=self.archives[path].read(ref['entry'])
        else:raw=Path(path).read_bytes()
        need(pin(raw)==ref['pin'],'fixed reference identity '+path+' '+str(ref.get('entry')))
        return raw
    def unpack(self, ref):
        raw=self.raw(ref)
        return gzip.decompress(raw) if ref.get('gzip') else raw
    def close(self):
        for value in self.archives.values():value.close()

def compare(values,baseline):
    differences=[a-b for a,b in zip(values,baseline)]
    return {'root_delta_exact':str(differences[0]),'root_delta_display':float(differences[0]),
        'negative_states':sum(d<0 for d in differences),'positive_states':sum(d>0 for d in differences),
        'zero_states':sum(d==0 for d in differences),'minimum_delta_display':float(min(differences))}

def word_diff(current,previous,width,np):
    need(len(current)==len(previous) and len(current)%(8*width)==0,'same complete raw F64 axes')
    a=np.frombuffer(current,dtype='<f8').reshape(-1,width);b=np.frombuffer(previous,dtype='<f8').reshape(-1,width)
    au=a.view('<u8');bu=b.view('<u8');mask=au!=bu
    need(np.isfinite(a).all() and np.isfinite(b).all(),'finite producer comparison')
    where=np.argwhere(mask)
    witness=None
    if len(where):
        row,col=map(int,where[0]);witness={'row':row,'column':col,'old_hex':float(b[row,col]).hex(),'current_hex':float(a[row,col]).hex()}
    return {'rows':len(a),'words':int(a.size),'bit_unequal_words':int(mask.sum()),
        'numeric_unequal_words':int((a!=b).sum()),'rows_with_bit_difference':int(mask.any(axis=1).sum()),
        'maximum_absolute_difference_display':float(np.max(np.abs(a-b))),'first_bit_difference':witness}

def forward_diff(current,previous,np):
    a=np.frombuffer(current,dtype='<f8').reshape(-1,50);b=np.frombuffer(previous,dtype='<f8').reshape(-1,50)
    fields={'Q6':(0,6),'belief':(6,7),'logit':(7,8),'mass33':(8,41),'bank9':(41,50),'forward50':(0,50)}
    return {name:word_diff(a[:,start:end].tobytes(),b[:,start:end].tobytes(),end-start,np)
            for name,(start,end) in fields.items()}

def evaluate_case(case,p,I,actors,parameters,reader,core,gate,np,save,budget,counts):
    raw=reader.raw(case['world']);world=json.loads(reader.unpack(case['world']))
    n=case['states'];need(len(world['states'])==len(world['masks'])==n,'complete original world axis')
    public=world['public'];names=list(actors)+list(parameters)
    actions={a:bytearray() for a in names};forwards={a:bytearray() for a in actors}
    qs={a:bytearray() for a in parameters};xs=bytearray();active={a:0 for a in parameters}
    prefix=case['output_name']+'/'
    save(prefix+'ORIGINAL_INPUTS.json.gz',raw)
    for i,state in enumerate(world['states']):
        if i%128==0:budget()
        legal=tuple(a for a,v in enumerate(world['masks'][i]) if v);predictions={}
        for name,actor in actors.items():
            counts['actor_started']=counts.get('actor_started',0)+1
            pred=actor.predict(public,state)
            counts['actor_completed']=counts.get('actor_completed',0)+1
            need(set(pred)=={'q','belief','logit','mass','bank'},'full original Actor output')
            need(len(pred['q'])==6 and len(pred['mass'])==33 and len(pred['bank'])==9,'Actor axes')
            words=pred['q']+[pred['belief'],pred['logit']]+pred['mass']+pred['bank']
            need(all(np.isfinite(v) for v in words),'finite Actor output')
            f=struct.pack('<50d',*words);forwards[name].extend(f)
            actions[name].append(gate.first_legal(f[:48],legal,counts));predictions[name]=pred
        pred=predictions['e6'];pub=I.ctx.ns['public_features'](public,state)
        x=np.r_[pub,pred['mass'],pred['bank']].astype('<f8').tobytes();need(len(x)==680,'original85 input')
        xs.extend(x);parent=struct.pack('<6d',*pred['q'])
        for name,(direction,alpha) in parameters.items():
            q,z,_=gate.forward(direction,alpha,x,parent,counts)
            actions[name].append(gate.first_legal(q,legal,counts));qs[name].extend(q);active[name]+=int(z>0)
    history=case['history'];old_actions={a:reader.raw(history[a]['actions']) for a in names}
    need(all(len(v)==n for v in old_actions.values()),'complete historical actions')
    changed={a:{i for i,(x,y) in enumerate(zip(actions[a],actions['e6'])) if x!=y} for a in names}
    result={k:case[k] for k in ('ordinal','output_name','group','split','case_id','states')}
    result.update(producer_differences={},arms={})
    for name,rawforward in forwards.items():
        save(prefix+name+'_FORWARD50.f64le.gz',gzip.compress(bytes(rawforward),mtime=0))
        old=history[name].get('forward')
        result['producer_differences'][name+'_forward']=forward_diff(bytes(rawforward),reader.unpack(old),np) if old else {'available':False,'reason':'historical complete R3 forward not included in fixed177 inputs'}
    save(prefix+'E6_X85.f64le.gz',gzip.compress(bytes(xs),mtime=0))
    result['producer_differences']['E6_X85']=word_diff(bytes(xs),reader.unpack(case['historical_x85']),85,np)
    for name,data in qs.items():
        save(prefix+name+'_Q6.f64le.gz',gzip.compress(bytes(data),mtime=0))
        result['producer_differences'][name+'_Q6']=word_diff(bytes(data),reader.unpack(history[name]['q6']),6,np)
    for name,data in actions.items():
        save(prefix+name+'_ACTIONS.u8',bytes(data))
        diffs=[i for i,(a,b) in enumerate(zip(data,old_actions[name])) if a!=b]
        result['arms'][name]={'action_differences_from_historical':len(diffs),'historical_action_difference_indices':diffs,
            'changed_actions_from_current_e6':len(changed[name]),'activated_states':active.get(name),'laws':{}}
    for lawname in ('independent','learned'):
        law=core.parse_law(world['raw_laws'][lawname],world['states'],world['masks'])
        current={};details={};historical={}
        for name in names:
            current[name],hit,calls,_=core.evaluate_policy(law,actions[name],changed[name]);details[name]=(hit,calls)
            historical[name]=list(map(F,json.loads(reader.unpack(history[name]['values'][lawname]))['values_exact']))
            need(len(historical[name])==n,'complete historical exact values')
            if bytes(actions[name])==old_actions[name]:
                need(current[name]==historical[name],'identical policy on fixed law must have identical exact value')
            save(prefix+name+'_'+lawname+'_VALUES.json.gz',gzip.compress(jb({'values_exact':list(map(str,current[name]))}),mtime=0))
        for name in names:
            value=current[name];hit,calls=details[name]
            baselines=['e6','r3']+(['bp_relu','bp_linear'] if name=='lp_linf' else [])
            result['arms'][name]['laws'][lawname]={'root_value_exact':str(value[0]),'root_value_display':float(value[0]),
                'expected_calls_exact':str(calls[0]),'expected_calls_display':float(calls[0]),
                'first_hit_changed_from_current_e6_exact':str(hit[0]),
                'historical_same_arm':compare(value,historical[name]),
                'current_comparisons':{b:compare(value,current[b]) for b in baselines},
                'incremental_gate_price_break_even_exact':str((value[0]-current['e6'][0])/calls[0]) if name in parameters else None}
    save(prefix+'SUMMARY.json',jb(result));return result

def aggregate(rows,names):
    definitions={'development177':('development177',None),'previous_validation64':('previous_validation64',None),
        'previous_validation64_iid':('previous_validation64','iid'),'previous_validation64_ood':('previous_validation64','ood')}
    result={}
    for title,(group,split) in definitions.items():
        selected=[r for r in rows if r['group']==group and (split is None or r['split']==split)]
        entry={'worlds':len(selected),'states':sum(r['states'] for r in selected),'arms':{},'producer_differences':{}}
        for name in names:
            arm={'historical_action_differences':sum(r['arms'][name]['action_differences_from_historical'] for r in selected),
                'worlds_with_historical_action_difference':sum(r['arms'][name]['action_differences_from_historical']>0 for r in selected),
                'changed_actions_from_current_e6':sum(r['arms'][name]['changed_actions_from_current_e6'] for r in selected),'laws':{}}
            for law in ('independent','learned'):
                details=[r['arms'][name]['laws'][law] for r in selected]
                all_comps={'historical_same_arm':[d['historical_same_arm'] for d in details]}
                for base in details[0]['current_comparisons']:all_comps['current_'+base]=[d['current_comparisons'][base] for d in details]
                rr={}
                for key,comps in all_comps.items():
                    roots=[F(c['root_delta_exact']) for c in comps];mean=sum(roots,F(0))/len(roots)
                    rr[key]={'negative_states':sum(c['negative_states'] for c in comps),
                        'positive_states':sum(c['positive_states'] for c in comps),'negative_roots':sum(x<0 for x in roots),
                        'positive_roots':sum(x>0 for x in roots),'zero_roots':sum(x==0 for x in roots),
                        'worlds_with_any_negative_state':sum(c['negative_states']>0 for c in comps),
                        'mean_root_delta_exact':str(mean),'mean_root_delta_display':float(mean),
                        'worst_root_delta_display':float(min(roots))}
                calls=sum((F(d['expected_calls_exact']) for d in details),F(0))
                gain=sum((F(d['current_comparisons']['e6']['root_delta_exact']) for d in details),F(0))
                rr['conditional_gate_price_only']=({'mean_calls_display':float(calls/len(details)),
                    'equal_world_break_even_exact':str(gain/calls),'equal_world_break_even_display':float(gain/calls)}
                    if name in ('lp_linf','bp_relu','bp_linear') else None)
                arm['laws'][law]=rr
            arm['finite_group_gate_vs_current_e6']=(all(arm['laws'][law]['current_e6']['negative_states']==0 and
                arm['laws'][law]['current_e6']['positive_roots']>0 for law in ('independent','learned'))
                if name in ('lp_linf','bp_relu','bp_linear') else None)
            entry['arms'][name]=arm
        for row in selected:
            for key,metrics in row['producer_differences'].items():
                leaves=metrics.items() if key.endswith('_forward') and 'available' not in metrics else [(None,metrics)]
                for leaf,metric in leaves:
                    label=key+'.'+leaf if leaf else key
                    dest=entry['producer_differences'].setdefault(label,{'available_worlds':0,'unavailable_worlds':0,
                        'words':0,'bit_unequal_words':0,'numeric_unequal_words':0,'rows_with_bit_difference':0,
                        'maximum_absolute_difference_display':0.,'first_witness':None})
                    if metric.get('available') is False:dest['unavailable_worlds']+=1;continue
                    dest['available_worlds']+=1
                    for field in ('words','bit_unequal_words','numeric_unequal_words','rows_with_bit_difference'):dest[field]+=metric[field]
                    dest['maximum_absolute_difference_display']=max(dest['maximum_absolute_difference_display'],metric['maximum_absolute_difference_display'])
                    if dest['first_witness'] is None and metric['first_bit_difference'] is not None:
                        dest['first_witness']={'case_id':row['case_id'],**metric['first_bit_difference']}
        result[title]=entry
    return result

def main():
    sys.set_int_max_str_digits(50000);sys.dont_write_bytecode=True
    wall,cpu=time.monotonic(),time.process_time()
    protocol_path=Path(sys.argv[1]);protocol_raw=protocol_path.read_bytes();p=json.loads(protocol_raw)
    out=Path(p['output']);out.mkdir(mode=0o700,parents=True,exist_ok=False)
    counts={};manifest=[];rows=[];reader=Reader();output_bytes=0
    result={'completed':False,'protocol':pin(protocol_raw),'new_worlds':0,'entropy_calls':0,
        'new_training':0,'new_parameter_selection':0,'unseen_test_claim':False,'production_NDU_qualified':False}
    def budget():need(time.monotonic()-wall<p['caps']['wall_seconds'],'fixed event wall cap')
    def save(name,raw):
        nonlocal output_bytes
        need(output_bytes+len(raw)<=p['caps']['output_bytes'],'fixed total output cap')
        path=out/name;path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        output_bytes+=len(raw);record={'name':name,**pin(raw)};manifest.append(record);return record
    try:
        for path,identity in p['inputs'].items():need(file_pin(path)==identity,'frozen input '+path)
        import numpy as np
        expected=json.loads(Path(p['numeric_profile']).read_bytes());need(profile(np)==expected,'initial fixed numerical producer')
        I=module(p['interfaces'],'epoch241_interfaces').load_interfaces(np,Path(p['source_root']))
        core=module(p['value_core'],'epoch241_value_core');gate=module(p['gate_core'],'epoch241_gate_core')
        parameters={name:gate.load_parameters(Path(path).read_bytes(),counts) for name,path in p['parameters'].items()}
        need(all(alpha==1. for _,alpha in parameters.values()),'unchanged frozen alpha1')
        models={name:json.loads(gzip.decompress(Path(path).read_bytes())) for name,path in p['models'].items()}
        cases=json.loads(Path(p['input_manifest']).read_bytes())['cases']
        need(len(cases)==241 and sum(c['states'] for c in cases)==105400,'exact fixed241 domain')
        verified_refs=0
        for case in cases:
            refs=[case['world'],case['historical_x85']]
            for values in case['history'].values():
                refs.append(values['actions']);refs.extend(values['values'].values())
                refs.extend(values[k] for k in ('forward','q6') if values.get(k))
            for ref in refs:reader.raw(ref);verified_refs+=1
        need(profile(np)==expected,'profile after fixed source and data load')
        save('ALL241_INPUTS_VERIFIED_BEFORE_ACTOR.json',jb({'worlds':len(cases),'states':105400,
            'reference_verifications':verified_refs,'actor_calls':0,'input_manifest':file_pin(p['input_manifest']),
            'runtime':expected,'model_identities':{k:p['inputs'][v] for k,v in p['models'].items()},
            'parameter_identities':{k:p['inputs'][v] for k,v in p['parameters'].items()}}))
        actors={name:I.Actor(model) for name,model in models.items()}
        prior_group=None
        for case in cases:
            if case['group']!=prior_group:
                need(profile(np)==expected,'same producer at cohort boundary');prior_group=case['group']
            budget();rows.append(evaluate_case(case,p,I,actors,parameters,reader,core,gate,np,save,budget,counts))
            need(counts['actor_completed']<=p['caps']['actor_calls'],'Actor call cap')
            if len(rows)%16==0:print(json.dumps({'phase':'fixed241_replay','worlds':len(rows),'actor_calls':counts['actor_completed']}),flush=True)
        need(len(rows)==241 and counts['actor_started']==counts['actor_completed']==210800,'all Actor calls complete')
        need(counts['gate_calls']==316200 and core.COUNTS['combined_backward_passes']==2410,'all gate and DP calls complete')
        need(profile(np)==expected,'same producer after all5 arms and all241 worlds')
        for path,identity in p['inputs'].items():need(file_pin(path)==identity,'input unchanged '+path)
        save('ALL_CASE_SUMMARIES.json',jb(rows))
        result.update(aggregate=aggregate(rows,list(actors)+list(parameters)),value_counts=dict(core.COUNTS),
            source_context_counts=I.context_counts,numeric_profile=expected,input_references_verified=verified_refs)
        save('FINAL_INPUT_AND_PROFILE_IDENTITY.json',jb({'unchanged_declared_top_level_inputs':True,
            'case_reference_pins_verified_at_use':True,'profile':expected,'worlds':241,'states':105400}))
        result['completed']=True
    except BaseException as error:
        result['error']={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
    finally:reader.close()
    result.update(counts=counts,worlds_completed=len(rows),cpu_seconds=time.process_time()-cpu,
        wall_seconds=time.monotonic()-wall,max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save('OUTPUT_MANIFEST.json',jb(manifest));record=save('RESULT.json',jb(result))
    print(json.dumps({'completed':result['completed'],'result':record,'error':result.get('error')}),flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main())
