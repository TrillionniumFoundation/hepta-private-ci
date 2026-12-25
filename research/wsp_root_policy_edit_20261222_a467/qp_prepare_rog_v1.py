"""Regenerate only frozen original177 data and qualify the fixed ROG runtime."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
os.sched_setaffinity(0,{max(os.sched_getaffinity(0))})
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip,hashlib,importlib.util,io,json,resource,signal,sys,time,traceback,zipfile
from pathlib import Path

def encoded(x):
    return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def pin(x):return dict(bytes=len(x),sha256=hashlib.sha256(x).hexdigest())

def load_module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

def main():
    args=argparse.ArgumentParser()
    args.add_argument('protocol',type=Path);args.add_argument('sha256')
    args=args.parse_args()
    raw=args.protocol.read_bytes();assert hashlib.sha256(raw).hexdigest()==args.sha256
    p=json.loads(raw)
    assert p['schema']=='hepta-QP-resource-qualification-v1'
    assert pin(Path(__file__).read_bytes())==p['source']
    root=Path(p['output_root']);root.mkdir(mode=0o700,exist_ok=False)
    started,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(90,91))
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
    def expired(*args):raise TimeoutError('qualification wall120')
    signal.signal(signal.SIGALRM,expired);signal.alarm(120)
    counts=Counter()
    result=dict(schema='hepta-QP-resource-result-v1',completed=False,
        protocol_sha256=args.sha256,new_worlds=0,confirmation_worlds_read=0,
        real_weight_updates=0,real_neural_gradient_steps=0,production_adoption=False)
    def save(name,value,binary=False):
        target=root/name
        data=value if binary else encoded(value)
        assert len(data)<=4*1024**2
        used=sum(q.stat().st_size for q in root.rglob('*') if q.is_file())
        assert used+len(data)<=64*1024**2
        target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with target.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
        target.chmod(0o600)
        return dict(file=name,**pin(data))
    save('START.json',dict(protocol=p,source_sha256=p['source']['sha256']))
    try:
        bundle=Path(p['bundle']['file']);assert pin(bundle.read_bytes())=={k:p['bundle'][k] for k in ('bytes','sha256')}
        with zipfile.ZipFile(bundle) as z:
            assert len(z.infolist())<=16
            for member in z.infolist():
                name=Path(member.filename)
                assert not name.is_absolute() and '..' not in name.parts and not member.is_dir()
                assert member.file_size<=4*1024**2
                save('inputs/'+str(name),z.read(member),binary=True)
        data=json.loads((root/'inputs/DEVELOPMENT177.json').read_bytes())
        assert data['worlds']==177 and data['states']==76984 and len(data['targets'])==101
        import numpy as np
        import scipy
        assert np.__version__==p['runtime']['numpy'] and scipy.__version__==p['runtime']['scipy']
        assert sys.version==p['runtime']['python']
        materials=Path(p['materials'])
        raw=(materials/'MATERIALS_MANIFEST.json').read_bytes();assert pin(raw)==p['materials_manifest']
        manifest=json.loads(raw);read_files=[]
        required=[name for name in manifest if name.startswith('source_closure/') or name in ('fresh_interfaces_4304.py','confirmation_models/e6.json.gz')]
        for name in required:
            raw=(materials/name).read_bytes()
            assert pin(raw)=={k:manifest[name][k] for k in ('bytes','sha256')},name
            read_files.append(str(materials/name))
        wrapper=load_module(materials/'fresh_interfaces_4304.py','original_development_interfaces')
        I=wrapper.load_interfaces(np,root=materials/'source_closure')
        model=json.loads(gzip.decompress((materials/'confirmation_models/e6.json.gz').read_bytes()))
        actor=I.Actor(model);network=actor.network
        own=I.planning['OwnTableLaw'](actor,I.ctx)
        all_out=[];all_actions=[];all_masks=[];rows=[]
        for case in data['cases']:
            public=case['public']
            mapping=I.planning['enumerate_states'](I.ctx,public,True,5461)
            states=sorted(mapping.values(),key=lambda x:x['tick'])
            indices={encoded(s).decode().strip():i for i,s in enumerate(states)}
            assert indices[encoded(I.ctx.initial(public)).decode().strip()]==0
            masks=np.asarray([I.ctx.legal(public,s) for s in states],dtype=bool)
            assert len(states)==case['states']
            assert pin(masks.astype('u1').tobytes())==case['legal']
            laws={}
            for name,law in (('learned',own),('independent',I.ctx.law)):
                oracle=I.ctx.Oracle(public,law,model['confusion'])
                raw=I.law_graph(I.ctx,public,states,indices,oracle)
                laws[name]={k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in raw.items()}
                counts['graph_calls']+=1
            world=dict(public=public,states=states,masks=masks.tolist(),root=0,raw_laws=laws)
            raw=encoded(world);assert pin(raw)==case['world_compact'],case['name']+'/world'
            world_record=save('worlds/'+case['name']+'.json.gz',gzip.compress(raw,mtime=0),binary=True)
            hidden=[];out=[]
            for state in states:
                mass,bank,pub=actor.represent(public,state)
                h=np.tanh(network['w1']@np.r_[pub,mass,bank]+network['b1'])
                hidden.append(h);out.append(network['w2']@h+network['b2'])
                counts['full_representation_calls']+=1
                counts['cached_parent_head_rows']+=1
            hidden=np.asarray(hidden,dtype='<f8');out=np.asarray(out,dtype='<f8')
            assert pin(hidden.tobytes())==case['hidden48'],case['name']+'/hidden'
            assert pin(out.tobytes())==case['parent_out'],case['name']+'/out'
            belief=1/(1+np.exp(-np.clip(out[:,3],-700,700)))
            scores=np.column_stack((np.zeros(len(out)),out[:,:3],1-2*belief,2*belief-1))
            actions=np.argmax(np.where(masks,scores,-np.inf),axis=1).astype('u1')
            assert pin(actions.tobytes())==case['parent_actions'],case['name']+'/actions'
            stream=io.BytesIO();np.save(stream,np.column_stack((hidden,np.ones(len(hidden)))),allow_pickle=False)
            feature_record=save('features/'+case['name']+'.npy',stream.getvalue(),binary=True)
            rows.append(dict(case,world=world_record,features=feature_record))
            all_out.append(out);all_actions.append(actions);all_masks.append(masks)
            counts['world_identity_checks']+=1;counts['hidden_identity_checks']+=1;counts['out_identity_checks']+=1
            if len(rows)%30==0:print(json.dumps(dict(worlds=len(rows),CPU=time.process_time()-cpu)),flush=True)
        out=np.concatenate(all_out);actions=np.concatenate(all_actions);masks=np.concatenate(all_masks)
        assert len(out)==76984
        belief=1/(1+np.exp(-np.clip(out[:,3],-700,700)))
        z0=np.column_stack((np.zeros(len(out)),out[:,:3],1-2*belief,2*belief-1))
        fixed={}
        fixed['out']=save('OUT4.f64le',out.astype('<f8').tobytes(),binary=True)
        fixed['scores']=save('SCORES6.f64le',z0.astype('<f8').tobytes(),binary=True)
        fixed['actions']=save('PARENT_ACTIONS.u8',actions.tobytes(),binary=True)
        fixed['masks']=save('MASKS.u8',masks.astype('u1').tobytes(),binary=True)
        bad_counts={}
        for law in ('learned','independent'):
            bad=np.frombuffer(gzip.decompress((root/'inputs'/('BAD_'+law+'.u8.gz')).read_bytes()),dtype='u1').reshape(76984,6)
            assert not bad[np.arange(76984),actions].any()
            bad_counts[law]=int(bad.sum())
        terminal_certificates=[]
        epsilon=F(1,2**20)
        for ordinal,target in enumerate(data['targets']):
            row,t=target['root_index'],target['target']
            if t not in (0,4,5):continue
            for rival in (0,4,5):
                if rival==t or not masks[row,rival]:continue
                gap=F(float(z0[row,t]))-F(float(z0[row,rival]))
                if gap<epsilon:
                    terminal_certificates.append(dict(ordinal=ordinal,name=target['name'],target=t,rival=rival,
                        exact_fixed_score_gap=str(gap),required_margin=str(epsilon),
                        reason='zero coefficient row contradicts required unique target margin'))
                    break
        geometry=load_module(Path(p['geometry']['file']),'fixed_geometry_qualification')
        assert pin(Path(p['geometry']['file']).read_bytes())=={k:p['geometry'][k] for k in ('bytes','sha256')}
        toy=geometry.qualification();assert toy['completed']
        save('GEOMETRY_QUALIFICATION.json',toy)
        save('FIXED_TERMINAL_CERTIFICATES.json',terminal_certificates)
        dataset=dict(schema='hepta-QP-regenerated-original177-v1',worlds=177,states=76984,
            cases=rows,targets=data['targets'],radius=data['radius'],global_arrays=fixed,
            materials=p['materials'],materials_manifest=p['materials_manifest'],
            both_laws_are_development=True,confirmation_data_used=False,
            terminal_target_certificates='FIXED_TERMINAL_CERTIFICATES.json')
        identity=save('DATASET.json',dataset)
        save('SOURCE_READS.json',read_files)
        result.update(completed=True,dataset=identity,bad_counts=bad_counts,
            targets=101,exact_constant_target_rejections=len(terminal_certificates),
            remaining_numerical_targets=101-len(terminal_certificates),
            runtime=dict(numpy=np.__version__,scipy=scipy.__version__,python=sys.version))
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        result.update(counts=dict(counts),CPU_seconds=time.process_time()-cpu,
            wall_seconds=time.monotonic()-started,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save('RESULT.json',result)
        print(json.dumps(result,sort_keys=True),flush=True)
    if not result['completed']:raise RuntimeError(result['error'])

if __name__=='__main__':main()
