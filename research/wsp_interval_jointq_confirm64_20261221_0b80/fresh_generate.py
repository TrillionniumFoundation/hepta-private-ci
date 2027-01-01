"""One saved tape; freeze all64 worlds/laws before any Actor."""
from pathlib import Path
import gzip,hashlib,json,os,sys,time,traceback
import numpy as np
import fresh_interfaces_4304 as wrapper
from event_io import Writer,need,pin,read,json_read,jb

def main(root):
    root=Path(root).resolve();start,cpu=time.monotonic(),time.process_time()
    p_raw=read(root/'FRESH_PROTOCOL_FROZEN.json');protocol=json.loads(p_raw)
    for name,identity in protocol['files'].items():read(root/name,identity)
    out=Writer(root/'generation');counts=dict(entropy_calls=0,Actor_calls=0,graph_calls=0,graph_states=0)
    result=dict(completed=False,protocol=pin(p_raw));rows=[];cases=[]
    def budget():need(time.process_time()-cpu<900 and time.monotonic()-start<1200,'generation budget')
    try:
        closure=root/'source_closure';known=wrapper.load_history(closure)
        need(len(known)==4304,'frozen complete4304 history')
        interfaces=wrapper.load_interfaces(np,root=closure)
        tape=os.urandom(131072);counts['entropy_calls']+=1
        out.save('ENTROPY_TAPE.bin',tape)
        with (out.root/'PROPOSALS.jsonl').open('xb') as log:
            def record(row):log.write(jb(row));log.flush();os.fsync(log.fileno())
            rows,sampling=wrapper.sample_saved_tape(np,interfaces,tape,known,
                'hepta_wsp_six_arm_confirm64_20261221_0b80',record,budget)
        out.manifest.append(dict(name='PROPOSALS.jsonl',**pin(read(out.root/'PROPOSALS.jsonl'))))
        out.bytes+=(out.root/'PROPOSALS.jsonl').stat().st_size
        out.json('ALL64_PUBLICS_BEFORE_GRAPHS.json',rows);out.json('SAMPLING_RECEIPT.json',sampling)
        oldraw=read(closure/'known_history/NEXT_KNOWN4304.private.jsonl')
        history=[json.loads(line) for line in oldraw.decode().splitlines()];seen=set(history);new=[]
        for row in rows:
            if row['signature'] not in seen:new.append(row['signature']);seen.add(row['signature'])
        allhistory=history+new
        out.save('NEXT_KNOWN.private.jsonl',oldraw+b''.join((json.dumps(x)+'\n').encode() for x in new))
        out.save('NEXT_KNOWN.sha256.bin',b''.join(hashlib.sha256(x.encode()).digest() for x in allhistory))
        model=json_read(root/'allowed/e6.json.gz');policy=interfaces.Actor(model)
        ownlaw=interfaces.planning['OwnTableLaw'](policy,interfaces.ctx)
        for wi,row in enumerate(rows):
            budget();public=row['public'];name='confirmation_'+str(wi).zfill(3)
            state_map=interfaces.planning['enumerate_states'](interfaces.ctx,public,True,5461)
            states=sorted(state_map.values(),key=lambda s:s['tick'])
            indices={jb(s).decode().strip():i for i,s in enumerate(states)}
            initial=indices[jb(interfaces.ctx.initial(public)).decode().strip()];need(initial==0,'initial root0')
            masks=[interfaces.ctx.legal(public,s) for s in states];laws={}
            for lawname,law in (('learned',ownlaw),('independent',interfaces.ctx.law)):
                oracle=interfaces.ctx.Oracle(public,law,model['confusion'])
                raw=interfaces.law_graph(interfaces.ctx,public,states,indices,oracle)
                laws[lawname]={k:(v.tolist() if isinstance(v,np.ndarray) else v) for k,v in raw.items()}
                counts['graph_calls']+=1
            counts['graph_states']+=len(states);need(counts['graph_states']<=349504,'total graph state cap')
            world=dict(public=public,states=states,masks=masks,root=initial,raw_laws=laws)
            rp=out.json(name+'/WORLD.json.gz',world)
            ap=out.json('allowed/'+name+'/WORLD.json.gz',{k:world[k] for k in ('public','states','masks','root')})
            cases.append(dict(case_id=name,output_name=name,ordinal=wi,group='new_confirmation64',split=row['split'],
                states=len(states),world='generation/'+rp['name'],world_pin={k:rp[k] for k in ('bytes','sha256')},
                allowed_world='generation/'+ap['name'],allowed_pin={k:ap[k] for k in ('bytes','sha256')},
                signature=row['signature'],proposal_slot=row['slot']))
            if (wi+1)%16==0:print(json.dumps(dict(phase='all_graphs_before_Actor',worlds=wi+1)),flush=True)
        need(len(cases)==64 and counts['Actor_calls']==0,'all64 graph freeze before Actor')
        out.json('ALL_GRAPHS_BEFORE_ACTOR.json',dict(cases=cases,counts=counts,source_identity=interfaces.source_identity))
        result.update(completed=True,worlds=64,next_history_count=len(allhistory),proposal_counts=sampling['counts'])
    except BaseException as exc:
        result['error']=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    result.update(counts=counts,cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start)
    out.json('RESULT.json',result);out.finish()
    print(json.dumps(result),flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main(sys.argv[1]))
