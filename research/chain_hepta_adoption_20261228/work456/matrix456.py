"""Five fixed local subtrials. Use python3 -IB matrix456.py ROOT PG11."""
from pathlib import Path
from types import SimpleNamespace
import base64
import contextlib
import hashlib
import io
import platform
import runpy
import struct
import sys
import tempfile
import time

P=Path(__file__).resolve()
DRIVER='21c89d712a46888510835e7d942b32e43438efe80852c9e5c2b2d6abe001a69b'
PLAN='44710c4276a14d0924b92c01a6c547eeb3fdb1aa91f0f7d8f76643124fff6851'
GRID=[(2931,10),(2932,3),(2932,10),(2933,3),(2933,10)]
# Config pin, ordered training starts, chapter/step/offset digest; all pre-run.
PINS={
    2931:('65eb100c8376b53974b854fe2fc9d66ce8d4edff1e3f9a1babbabdb77f879233',
          'e46b479ca5c6ca43020488ce7f1371985ab09ea4c56916fa8650f84b890817e1',
          '297619380076df0f5fc481f0ea2fac3f0441b392b7d958a40cb776560ed19567'),
    2932:('767ecf48dc42395ae699db1a37512254a3827bbb0e7b19d30ea1323fed2df69a',
          '20d1f64340119c004b75160e2d456616909223cfcdddc365121e7c91412b96dc',
          'dd3bb13a4eee3339af0133f47ff6700a6aa0ef327302bf58fe465900d5d38cc6'),
    2933:('b6cbb3b1a84c7360186019146b98a69eb63fb9f7028266dfe732b2f58639e706',
          '7d0b46ce0e3991719d8388d0d3a5a5e700c67be212e9f03e2360e22d6b505381',
          'cadd6723da54ac42b3c473ab05af4839915955ff37abd22fad4e89441a8292b2')}
GROUPS=('input_embedding','recurrent_body','output_decoder')

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def parent():
    path=P.with_name("run442.py")
    if digest(path.read_bytes())!=DRIVER:
        raise ValueError("P442 pin")
    return runpy.run_path(str(path))

def fail(exc,base):
    tb=exc.__traceback__
    sites=[]
    allowed=set(base['PINS'])|{P.name,'run442.py'}
    while tb:
        name=Path(tb.tb_frame.f_code.co_filename).name
        if name in allowed:
            sites.append([name,tb.tb_lineno])
        tb=tb.tb_next
    return dict(error=type(exc).__name__,sites=sites)

def model_id(model):
    return digest(b''.join(t.detach().cpu().numpy().astype('<f4').tobytes()for t in model.parameters()))

def norms(record):
    return [record['squared_l2_by_group'][k]for k in GROUPS]

def trial(base,tt,profiles,classes,data,out,seed,milli):
    need=base["need"]
    expected,starts,positions=PINS[seed]
    cache={}
    def factory():
        need(not cache,'one fresh model')
        model,config=profiles.create_profile(classes,'default',seed,32,2)
        need(config['configuration_sha256']==expected and all(t.device.type=='cpu' for t in model.parameters()),'fresh config')
        cache.update(model=model,initial=model_id(model),
                     before={k:t.detach().cpu().clone()for k,t in model.named_parameters()})
        return model
    class Observe(base['Tap']):
        def observe(self,model,x,y):
            if self.mode is None and self.steps==1:
                cache['first']=norms(tt.parameter_change(model,cache['before']))
            return super().observe(model,x,y)
        def scoring(self,model,*args):
            # Last call is the one and only test, after load_state_dict.
            cache.setdefault('snapshots',[]).append(model_id(model))
            return super().scoring(model,*args)
    options=SimpleNamespace(**dict(base['OPTIONS'],lr=milli/1000))
    out.mkdir()
    begin=time.perf_counter_ns()
    with Observe(tt,data) as tap:
        report=tt.train_arm(factory,base['ARM'],seed,data,options,out)
    measured=time.perf_counter_ns()-begin
    d=tap.result()
    d.pop('test_means')
    # Keep all 48 saved binary32 totals. Archive does not contain token losses.
    scores=d.pop('test_groups')
    encoded=struct.pack('>48f',*scores)
    need(list(struct.unpack('>48f',encoded))==scores,'group encoding')
    d['sums_f32be']=base64.b64encode(encoded).decode()
    win=d['windows']
    win['same_stream']=(win['starts']==starts and win['locations']==positions)
    rows=report['validation_history']
    need([[x['step'],x['validation']['target_bytes'],x['validation']['chunks'],x['validation']['nll_nats_per_byte']]
          for x in rows]==d['validation'] and report['test']['nll_nats_per_byte']==d['test'][-1],'scores')
    chosen=report['selected_step']
    keep=min(range(5),key=lambda j:rows[j]['validation']['nll_nats_per_byte'])
    need(chosen==rows[keep]['step'] and len(cache['snapshots'])==6,'selection')
    final=model_id(cache['model'])
    saved=cache['snapshots'][keep]
    d.update(initial=cache['initial'],final=final,selected=chosen,
             selected_digest=saved,test_start=cache['snapshots'][-1],
             reload_ok=saved==cache['snapshots'][-1]==final,checkpoint=report['checkpoint_sha256'],
             config=expected,parameters=report['parameters'],declared_updates=report['train_token_updates'],
             changed=report['selected_checkpoint_has_trained_all_three_groups'],
             finite_gradient=report['first_update_gradient']['all_three_groups_receive_gradient'],
             gradient=norms(report['first_update_gradient']),first_delta=cache['first'],
             selected_delta=norms(report['selected_parameter_change']),
             validation_metrics=[[x['step'],x['train_objective_nats'],x['pre_clip_gradient_norm']]for x in rows[1:]],
             risk=report['test']['chunk_entropic_risk_nats'],seconds=report['elapsed_seconds'],
             training_wall_ns=measured,engine=tap.rng.random.bit_generator.__class__.__name__)
    return d

def matrix(base,state,root,book):
    need=base['need']
    data=base["sources"](root)
    with tempfile.TemporaryDirectory(prefix='trial456-') as folder:
        tmp=Path(folder).resolve()
        need(tmp!=root and root not in tmp.parents,'separate outputs')
        repo=tmp/'source'
        for name,raw in data.items():
            path=repo/name
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as f:
                f.write(raw)
        src=repo/base['NATURAL']
        names=('corpus','decode','text_models','memory_profiles','train_text')
        need(not any(k in sys.modules for k in names),'isolated imports')
        sys.path.insert(0,str(src))
        import corpus,memory_profiles,text_models,train_text
        sys.path.pop(0)
        for k in names:
            p=Path(sys.modules[k].__file__)
            need(p==src/(k+'.py') and digest(p.read_bytes())==base["PINS"][p.name][1],"origin")
        chapters,manifest=corpus.load_book(book,base['BOOK'])
        need([len(chapters[i])for i in range(1,13)]==base['SIZES'] and
             digest(b''.join(bytes.fromhex(c['sha256'])for c in manifest['chapters']))==base['CHAPTERS'],'source slices')
        for a in chapters.values():
            a.setflags(write=False)
        classes=text_models.hcsn_types(repo)
        for i,(seed,milli) in enumerate(GRID):
            state["stage"]="training"
            row=dict(seed=seed,milli=milli)
            state['runs'].append(row)
            try:
                row.update(trial(base,train_text,memory_profiles,classes,chapters,tmp/str(i),seed,milli))
            except Exception as exc:
                row.update(fail(exc,base))
    state['removed']=not tmp.exists()
    state['stage']='partial' if any('error'in z for z in state['runs']) else 'complete'

def run(argv):
    start=time.perf_counter_ns()
    base=parent()
    state=dict(schema="P456-v1",script=digest(P.read_bytes()),driver=DRIVER,plan=PLAN,
               python=platform.python_version(),stage="start",runs=[])
    ok=False
    try:
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            base['need'](len(argv)==2,'two inputs')
            base['main'](state,argv,True)
            state.pop('seed')
            state.pop('configuration')
            state["stage"]="projection"
            matrix(base,state,*(Path(v).resolve() for v in argv))
            ok=state['stage']=='complete'
    except Exception as exc:
        state.update(fail(exc,base))
    state['wall_ns']=time.perf_counter_ns()-start
    print(base['packed'](state))
    return 0 if ok else 1

if __name__=='__main__':
    raise SystemExit(run(sys.argv[1:]))
