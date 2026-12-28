"""Fixed eight-old-world qualification and matched full/fused timing.
Reads retained states only; no world generator, PMF evaluation or weight update.
"""
import argparse,ast,copy,gzip,hashlib,json,os,sys,time,types,traceback
from collections import Counter
from pathlib import Path
START_CPU,START_WALL=time.process_time(),time.monotonic()
LABELS=('e6','direct','adam')
THREADS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')
PASSES=128
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def wire(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def need(x,msg):
    if not x:raise ValueError(msg)
def read(p,expected=None):
    b=Path(p).read_bytes();need(len(b)<64<<20,'BOUNDED_INPUT')
    if expected is not None:need(pin(b)==expected,'INPUT_PIN:'+str(p))
    return b
def module(name,raw,path):
    m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);return m

def main():
    p=argparse.ArgumentParser();p.add_argument('--study',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    need(all(os.environ.get(k)=='1' for k in THREADS),'ONE_THREAD_ENV')
    a.out.mkdir(parents=True,exist_ok=False,mode=0o700)
    result={'schema':'hepta.wsp.fused-three-original-heads-qualification.v1','passed':False,'new_worlds':0,'new_PMFs':0,'weight_updates':0,'production_eligible':False}
    (a.out/'RUN_INTENT.public.json').write_bytes(wire(result))
    counts=Counter();fpath=a.study/'FROZEN_BINDING.private.json';fr=read(fpath)
    need(pin(fr)['sha256']=='c58ac7a78bd414916160581c23d7f1d59f8fedabac6181226bbf305724de4535','OLD_STUDY_FREEZE')
    freeze=json.loads(fr);request=freeze['request'];srcroot=Path(request['source_root'])
    source={n:read(srcroot/n,i) for n,i in freeze['sources'].items()}
    helper_path=Path(__file__).with_name('fused_forward.py');helper=read(helper_path)
    names=sorted(p.relative_to(a.study/'states').as_posix() for p in (a.study/'states').glob('*/*.jsonl.gz'))[:8]
    need(names==[f'iid/{i:04d}.jsonl.gz' for i in range(8)],'LEXICOGRAPHIC_OLD_WORLD_SELECTION')
    inputs={}
    for n in names:
        for rel in ('states/'+n,'proposals/'+n.removesuffix('.jsonl.gz')+'.json'):
            inputs[rel]=pin(read(a.study/rel))
    protocol={'schema':'hepta.wsp.fixed-eight-old-world-fused.protocol.v1',
        'old_study_freeze':pin(fr),'old_state_files':names,'old_input_identities':inputs,
        'selection':'lexicographically first eight retained states relative paths, fixed before any prediction',
        'old_inputs_read':'retained states and public proposals only; no old PMF values, independent truth table or entropy contents',
        'models':freeze['model_pins'],'sources':{n:pin(v) for n,v in source.items()},
        'runner':pin(Path(__file__).read_bytes()),'fused_helper':pin(helper),
        'complete_output_fields':['q6','belief','mass33','bank9','logit'],
        'original_encoder_shape':[48,85],'each_original_head_shape':[4,48],
        'head_operations':'three separate original-shaped F64 matvec+bias; no affine delta and no stacked GEMM',
        'cross_call_cache':False,'functional_passes_per_method':1,'warmup_passes_per_method':2,
        'timed_blocks':['full','fused','fused','full'],'corpus_passes_per_block':PASSES,
        'timed_passes_per_method':2*PASSES,'comparison_scope':'three complete predictions for every same retained state; no different-cache ratio',
        'CPU_abort_seconds':60,'new_quality_claim':False,'new_worlds':0,'new_PMF_calls':0,'parameter_updates':0}
    (a.out/'PROTOCOL.public.json').write_bytes(wire(protocol))
    import numpy as np
    ordered=(('evidence_io','evidence_io.py'),('common','reference/common.py'),('rn64_reference','reference/rn64_reference.py'),
      ('selection_contract','selection_contract.py'),('capture_head','reference/capture_head.py'),
      ('actor_loader','actor_loader.py'),('actor_check','actor_check.py'),('fp_environment','fp_environment.py'))
    mods={name:module(name,source[path],srcroot/path) for name,path in ordered}
    loader=mods['actor_loader'];Policy,legal,choose,capsule=loader.load(np,{n:source['reference/'+n] for n in loader.PINS},counts)
    # The unchanged original method has one encoder and one head matmul, unconditional.
    tree=ast.parse(source['reference/joint_deploy.py']);pred=next(x for x in ast.walk(tree) if isinstance(x,ast.FunctionDef) and x.name=='predict')
    need(sum(isinstance(x,ast.MatMult) for x in ast.walk(pred))==2,'TWO_ORIGINAL_MATMULS')
    objects={l:json.loads(gzip.decompress(read(v['path'],v['identity']))) for l,v in request['models'].items()}
    actors={l:Policy(objects[l]) for l in LABELS};check=mods['actor_check']
    def protected(obj):
        c=copy.deepcopy(obj)
        for i in range(3):c['network']['w2'][i]=None;c['network']['b2'][i]=None
        return wire(c)
    need(all(protected(objects[l])==protected(objects['e6']) for l in LABELS),'ALL_PROTECTED_ARTIFACT_BYTES')
    for actor in actors.values():
        for array in list(actor.network.values())+list(actor.tables.values())+[actor.mask,actor.confusion]:array.setflags(write=False)
    before={l:check.actor_fingerprint(np,x) for l,x in actors.items()}
    fuse=module('fused_forward',helper,helper_path).SharedRepresentationForward(np,actors,counts)
    fenv=mods['fp_environment'].ReadOnlyFenv(mods['evidence_io'],json.loads(source['FENV_CONTRACT.private.json']),counts)
    controls=fenv.observe()['controls']
    profile={'python':sys.version,'numpy':np.__version__,'executable':sys.executable,'thread_environment':{k:os.environ[k] for k in THREADS},'fenv':controls}
    try:
        import threadpoolctl
        profile['threadpools']=threadpoolctl.threadpool_info()
        need(all(x['num_threads']==1 for x in profile['threadpools']),'OBSERVED_ONE_THREAD')
    except ImportError:profile['threadpoolctl_available']=False
    (a.out/'NUMERIC_PROFILE.private.json').write_bytes(wire(profile))
    corpus=[]
    for name in names:
        proposal='proposals/'+name.removesuffix('.jsonl.gz')+'.json'
        wr=read(a.study/proposal,inputs[proposal]);public=json.loads(wr)['public']
        sr=read(a.study/'states'/name,inputs['states/'+name]);rows=[json.loads(x) for x in gzip.decompress(sr).splitlines() if x]
        need(rows,'VISIBLE_STATES')
        for row in rows:
            state=row['state'];need(pin(wire(state))==row['identity'],'STATE_IDENTITY')
            corpus.append({'public':public,'state':state,'world_file':name,'state_identity':row['identity'],'public_identity':pin(wire(public))})
    need(corpus,'NONEMPTY_FIXED_CORPUS')
    corpus_pin=pin(wire([{k:v for k,v in x.items() if k not in ('public','state')} for x in corpus]))
    def full(public,state):
        out={}
        for l in LABELS:
            counts['full_Actor_predict_attempts']+=1
            out[l]=actors[l].predict(public,state)
            counts['full_Actor_predict_returns']+=1
            counts['full_representation_returns']+=1
            counts['full_encoder_returns_source_bound']+=1
            counts['full_head_returns_source_bound']+=1
        return out
    def raw(outputs):
        return {l:check.prediction_bytes(outputs[l]) for l in LABELS}
    def evaluate(method):
        fn=full if method=='full' else fuse.predict_all
        return [fn(x['public'],x['state']) for x in corpus]
    expected=[];observations=[];functional_before=dict(counts)
    for item in corpus:
        before_input=wire([item['public'],item['state']])
        need(fenv.observe()['controls']==controls,'FENV_BEFORE')
        base_predictions=full(item['public'],item['state']);fused_predictions=fuse.predict_all(item['public'],item['state'])
        b=raw(base_predictions);f=raw(fused_predictions)
        need(fenv.observe()['controls']==controls,'FENV_AFTER')
        need(b==f,'FULL_FUSED_WORD_IDENTITY')
        need(wire([item['public'],item['state']])==before_input,'INPUT_UNCHANGED')
        mask=legal(item['public'],item['state'])
        for l in LABELS:
            need(choose(base_predictions[l],mask)==choose(fused_predictions[l],mask),'ORIGINAL_ACTION_IDENTITY')
            counts['functional_original_action_pairs']+=1
        expected.append(b)
        observations.append({'world_file':item['world_file'],'state_identity':item['state_identity'],'public_identity':item['public_identity'],
          'full':{l:{k:v.hex() for k,v in x.items()} for l,x in b.items()},
          'fused':{l:{k:v.hex() for k,v in x.items()} for l,x in f.items()}})
    obsraw=wire(observations);(a.out/'WORD_OBSERVATIONS.private.json.gz').write_bytes(gzip.compress(obsraw,mtime=0))
    def verify(outputs):
        h=hashlib.sha256()
        for i,item in enumerate(outputs):
            r=raw(item);need(r==expected[i],'REPEATED_FULL_OUTPUT_IDENTITY')
            for l in LABELS:
                for k in ('q6','belief','mass','bank','out4'):h.update(r[l][k])
        return h.hexdigest()
    warm_before=dict(counts);warmcpu,warmwall=time.process_time(),time.monotonic()
    for _ in range(2):
        for method in ('full','fused'):verify(evaluate(method))
    warm={'CPU_seconds':time.process_time()-warmcpu,'wall_seconds':time.monotonic()-warmwall}
    blocks=[]
    for bi,method in enumerate(('full','fused','fused','full')):
        c0=dict(counts);compute_cpu=compute_wall=verify_cpu=verify_wall=0.;digest=None
        for rep in range(PASSES):
            need(time.process_time()-START_CPU<60,'FROZEN_CPU_CAP')
            need(fenv.observe()['controls']==controls,'TIMED_FENV_BEFORE')
            cc,cw=time.process_time(),time.monotonic();outputs=evaluate(method)
            compute_cpu+=time.process_time()-cc;compute_wall+=time.monotonic()-cw
            cc,cw=time.process_time(),time.monotonic();actual=verify(outputs)
            verify_cpu+=time.process_time()-cc;verify_wall+=time.monotonic()-cw
            need(digest is None or actual==digest,'BLOCK_OUTPUT_DIGEST')
            digest=actual;need(fenv.observe()['controls']==controls,'TIMED_FENV_AFTER')
        delta={k:v-c0.get(k,0) for k,v in counts.items() if v!=c0.get(k,0)}
        blocks.append({'block':bi,'method':method,'corpus_passes':PASSES,'states_per_pass':len(corpus),'compute_CPU_seconds':compute_cpu,
          'compute_wall_seconds':compute_wall,'output_validation_CPU_seconds':verify_cpu,'output_validation_wall_seconds':verify_wall,
          'complete_output_digest_per_pass':digest,'counts':delta})
    after={l:check.actor_fingerprint(np,x) for l,x in actors.items()};need(before==after,'IMMUTABLE_MODELS')
    need(all(pin(read(a.study/n))==i for n,i in inputs.items()),'OLD_INPUTS_UNCHANGED')
    for l,v in request['models'].items():read(v['path'],v['identity'])
    sums={}
    for method in ('full','fused'):
        bs=[x for x in blocks if x['method']==method]
        sums[method]={k:sum(b[k] for b in bs) for k in ('corpus_passes','compute_CPU_seconds','compute_wall_seconds','output_validation_CPU_seconds','output_validation_wall_seconds')}
        sums[method]['counts']=dict(sum((Counter(b['counts']) for b in bs),Counter()))
    n=len(corpus)*2*PASSES
    need(sums['full']['counts']['full_Actor_predict_returns']==3*n,'FULL_TIMED_WORK')
    need(sums['fused']['counts']['fused_group_returns']==n and sums['fused']['counts']['fused_full_prediction_returns']==3*n,'FUSED_TIMED_WORK')
    need(sums['full']['counts']['full_encoder_returns_source_bound']==3*n and sums['fused']['counts']['fused_encoder_returns']==n,'ENCODER_REUSE_COUNT')
    result.update(passed=True,old_worlds=8,visible_states=len(corpus),corpus_identity=corpus_pin,
      complete_prediction_comparisons=3*len(corpus)*(1+4+4*PASSES),
      equality_check_scope='53 stored F64 words (50 unique values) per comparison: functional full-vs-fused, then each warmup/timed output vs original functional reference',
      functional_prediction_pairs=3*len(corpus),word_mismatches=0,checkpoint_inputs_unchanged=True,
      original_predict_unmodified=True,each_head_shape=[4,48],affine_delta_used=False,stacked_GEMM_used=False,
      network_arrays_readonly=True,cross_call_cache=False,warmup=warm,blocks=blocks,timed_method_totals=sums,
      all_counts=dict(counts),encoder_count_scope='Original one unconditional w1 matvec per returned pinned predict; fused counter after actual single w1 matvec. No hardware BLAS-entry tracing.',
      timing_scope='Same three model outputs and every same old visible state, ABBA two blocks each, 128 corpus passes per block; timing excludes output byte comparison equally. No cross-call caches.',
      numerical_scope='Observed pinned ROG NumPy/F64 runtime only; not an arbitrary BLAS proof or new quality result.',
      original_source_capsule=capsule,protocol=pin(read(a.out/'PROTOCOL.public.json')),private_word_observations=pin(read(a.out/'WORD_OBSERVATIONS.private.json.gz')),
      CPU_seconds_including_imports=time.process_time()-START_CPU,wall_seconds_including_imports=time.monotonic()-START_WALL,
      source=pin(Path(__file__).read_bytes()),fused_source=pin(helper))
    (a.out/'RESULT.public.json').write_bytes(wire(result))
    print(json.dumps({'passed':True,'visible_states':len(corpus),'functional_prediction_pairs':result['functional_prediction_pairs'],
      'timed_method_totals':sums,'result':pin(read(a.out/'RESULT.public.json')),'CPU_seconds':result['CPU_seconds_including_imports']}))
if __name__=='__main__':
    main()
