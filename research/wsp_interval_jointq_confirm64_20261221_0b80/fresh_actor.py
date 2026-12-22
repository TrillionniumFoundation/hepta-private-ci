"""One full E6/R3 forward per saved state; no truth data reads."""
from pathlib import Path
import gzip,json,os,struct,sys,time,traceback
import numpy as np
import allowed_context
from construct import first_legal
from event_io import Writer,need,pin,read,json_read,jb

def main(root):
    root=Path(root).resolve();start,cpu=time.monotonic(),time.process_time()
    protocol=json_read(root/'FRESH_PROTOCOL_FROZEN.json')
    need(json_read(root/'generation/RESULT.json')['completed'],'all graphs completed')
    gm={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in json_read(root/'generation/OUTPUT_MANIFEST.json')}
    graph_record=json_read(root/'generation/ALL_GRAPHS_BEFORE_ACTOR.json',gm['ALL_GRAPHS_BEFORE_ACTOR.json'])
    cases=graph_record['cases'];need(len(cases)==64 and graph_record['counts']['Actor_calls']==0,'64 graphs before any Actor')
    inputs={name:identity for name,identity in protocol['files'].items()
            if name.endswith('.py') and '/' not in name or name.startswith('pinned/') or name in ('allowed/e6.json.gz','allowed/r3.json.gz')}
    for c in cases:inputs[c['allowed_world']]=c['allowed_pin']
    out=Writer(root/'actor');opened=[];dependencies=tuple(protocol['dependency_read_directories'])
    permitted={str((root/x).resolve()) for x in inputs}
    written_manifests={'CANDIDATE_INPUT_MANIFEST.json','EVALUATION_INPUT_MANIFEST.json','ACTOR_COMPLETION_BOUNDARY.json'}
    def audit(event,args):
        if event!='open':return
        if isinstance(args[0],int):raise ValueError('unexpected fd open')
        path=str(Path(args[0]).resolve());mode=args[1] or '';flags=args[2]
        writing=any(x in str(mode) for x in 'wax+') or bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT))
        dep=any(path.startswith(x+'/') for x in dependencies)
        ok=(path.startswith(str(out.root)+'/') or path in {str(root/x) for x in written_manifests}) if writing else path in permitted or dep
        opened.append(dict(path=path,writing=writing,dependency=dep,allowed=ok));need(ok,'undeclared Actor open '+path)
    sys.addaudithook(audit)
    count=0;result={'completed':False};candidate_cases=[];evaluation_cases=[];evaluation_inputs={}
    try:
        for name,identity in inputs.items():read(root/name,identity)
        interfaces=allowed_context.load_allowed(root/'pinned')
        actors={a:interfaces.Actor(json_read(root/('allowed/'+a+'.json.gz'))) for a in ('e6','r3')}
        for case in cases:
            name=case['output_name'];world=json_read(root/case['allowed_world']);n=len(world['states'])
            buffers={a:bytearray() for a in actors};actions={a:bytearray() for a in actors};x85=bytearray()
            for state,mask in zip(world['states'],world['masks']):
                for a,actor in actors.items():
                    pred=actor.predict(world['public'],state);count+=1;need(count<=699008,'Actor upper cap')
                    words=pred['q']+[pred['belief'],pred['logit']]+pred['mass']+pred['bank']
                    need(len(words)==50 and all(np.isfinite(x) for x in words),'complete finite forward50')
                    buffers[a].extend(struct.pack('<50d',*words));actions[a].append(first_legal(pred['q'],mask))
                    if a=='e6':
                        pub=interfaces.ctx.deploy['public_features'](world['public'],state)
                        x85.extend(np.r_[pub,pred['mass'],pred['bank']].astype('<f8').tobytes())
            common={k:case[k] for k in ('case_id','output_name','ordinal','group','split','states')}
            c=dict(common,world=case['allowed_world'],forward={},actions={})
            e=dict(common,world=case['world'],legacy_reuse={},action_reuse={})
            evaluation_inputs[case['world']]=case['world_pin']
            for a in actors:
                for field,suffix,data in (('forward','_FORWARD50.f64le.gz',gzip.compress(bytes(buffers[a]),mtime=0)),
                                           ('actions','_ACTIONS.u8',bytes(actions[a]))):
                    p=out.save(name+'/'+a+suffix,data);relative='actor/'+p['name']
                    inputs[relative]={k:p[k] for k in ('bytes','sha256')};c[field][a]=relative
            out.save(name+'/E6_X85.f64le.gz',gzip.compress(bytes(x85),mtime=0))
            candidate_cases.append(c);evaluation_cases.append(e)
            if len(candidate_cases)%16==0:print(json.dumps(dict(phase='Actor',worlds=len(candidate_cases),Actor_calls=count)),flush=True)
        need(count==2*sum(x['states'] for x in cases),'exactly two complete Actors per state')
        cm=dict(schema='six-arm-allowed-input-v1',inputs=inputs,cases=candidate_cases,dependency_read_directories=list(dependencies))
        em=dict(schema='six-arm-evaluation-input-v1',inputs=evaluation_inputs,cases=evaluation_cases)
        for name,data in (('CANDIDATE_INPUT_MANIFEST.json',cm),('EVALUATION_INPUT_MANIFEST.json',em)):
            with (root/name).open('xb') as f:f.write(jb(data));f.flush();os.fsync(f.fileno())
        boundary=dict(Actor_calls=count,worlds=64,candidate_manifest=pin(jb(cm)),evaluation_manifest=pin(jb(em)),
                      graphs_before_Actor=gm['ALL_GRAPHS_BEFORE_ACTOR.json'])
        with (root/'ACTOR_COMPLETION_BOUNDARY.json').open('xb') as f:f.write(jb(boundary));f.flush();os.fsync(f.fileno())
        result.update(completed=True,boundary=boundary,arithmetic_audit=interfaces.arithmetic_audit)
    except BaseException as exc:
        result['error']=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    result.update(Actor_calls=count,cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,
                  opened_after_bootstrap=opened.copy(),worlds_completed=len(candidate_cases))
    out.json('RESULT.json',result);out.finish();print(json.dumps({k:result[k] for k in ('completed','Actor_calls','worlds_completed','cpu_seconds')}),flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main(sys.argv[1]))
