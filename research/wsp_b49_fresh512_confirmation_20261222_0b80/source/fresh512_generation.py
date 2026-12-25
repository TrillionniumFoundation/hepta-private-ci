"""One new tape, all public proposals, then complete formal graphs before Actor."""
from pathlib import Path
import hashlib,os
from fresh512_io import need,encode,pin
from fresh512_event import verify_history
import fresh512_sampler as sampler
import fresh512_actor as original_actor
import fresh_interfaces_4304 as original_interfaces


def run(np,ctx,reader,writer,protocol,index,previous,counts,check):
    need(not previous,'generation is first science phase')
    counts.update(entropy_started=0,entropy_returned=0,entropy_bytes=0,Actor_calls=0,
        graph_calls_started=0,graph_calls_completed=0,graph_states=0,worlds_started=0,worlds_completed=0,
        enumeration_started=0,enumeration_returned=0,Oracle_started=0,Oracle_returned=0,
        sampling=sampler.initial_counts())
    known,history=verify_history(reader,index['history'])
    model,raw_bodies=ctx.fixed_bodies(reader,index)
    arrays,body_evidence=original_actor.bodies(np,model,raw_bodies)
    writer.json('FIVE_BODIES_BEFORE_ENTROPY.json',body_evidence)
    for relative,ref in index['generation_sources'].items():reader.scope.admit(ref['path'],ref)
    for ref in index['generation_sources'].values():reader.raw(ref['path'],ref)
    # This original loader loads definitions and the fixed truth table only.
    # It does not call a model, a planner, schedule generator or maxDP.
    interfaces=original_interfaces.load_interfaces(np,Path(index['source_closure_root']))
    need(interfaces.ctx.protocol['n_grid']==31,'original hidden mass33 interface')
    writer.json('GENERATOR_SOURCE_IDENTITY.json',dict(source_identity=interfaces.source_identity,
        proposal=interfaces.proposal_identity,context_counts=interfaces.context_counts))
    check();counts['entropy_started']+=1;tape=os.urandom(131072);counts['entropy_returned']+=1;counts['entropy_bytes']+=len(tape)
    tape_ref=writer.raw('ENTROPY_TAPE.private.bin',tape)
    need(reader.raw(tape_ref['path'],tape_ref)==tape,'durable exact tape readback before draw')
    proposal_refs=[]
    def record(row):
        ref=writer.json('proposals/'+row['split']+'_'+str(row['slot']).zfill(4)+'.json',row)
        proposal_refs.append(ref)
    rows,sampling=sampler.sample(np,interfaces,tape,known,protocol['namespace'],record,check,counts['sampling'])
    public_ref=writer.json('ALL512_PUBLICS_BEFORE_GRAPHS.json',rows)
    need(reader.raw(public_ref['path'],public_ref)==encode(rows),'whole public schedule seal before graphs')
    writer.json('SAMPLING_RECEIPT.json',sampling)
    writer.json('PROPOSALS_INDEX.json',proposal_refs)
    history_list=sorted(known|{r['signature'] for r in rows})
    need(len(history_list)==6032,'all512 excluded from5520 and each other')
    writer.raw('NEXT_KNOWN6032.private.jsonl',b''.join(encode(x) for x in history_list))
    writer.raw('NEXT_KNOWN6032.sha256.bin',b''.join(hashlib.sha256(x.encode()).digest() for x in history_list))
    policy=interfaces.Actor(model);ownlaw=interfaces.planning['OwnTableLaw'](policy,interfaces.ctx)
    cases=[]
    for row in rows:
        check();counts['worlds_started']+=1;public=row['public'];name=row['case_id']
        counts['enumeration_started']+=1
        state_map=interfaces.planning['enumerate_states'](interfaces.ctx,public,True,5461)
        counts['enumeration_returned']+=1
        states=sorted(state_map.values(),key=lambda s:s['tick'])
        indices={encode(s).decode().strip():i for i,s in enumerate(states)}
        initial=indices[encode(interfaces.ctx.initial(public)).decode().strip()]
        need(initial==0 and states[initial]['charges']==0,'initial root0 and zero accrued fees')
        masks=[interfaces.ctx.legal(public,s) for s in states]
        allowed=dict(public=public,states=states,masks=masks,root=initial)
        allowed_ref=writer.zipped(name+'/ALLOWED_WORLD.json.gz',allowed);law_refs={}
        for lawname,law in (('learned',ownlaw),('independent',interfaces.ctx.law)):
            check();counts['Oracle_started']+=1
            oracle=interfaces.ctx.Oracle(public,law,model['confusion'])
            counts['Oracle_returned']+=1;counts['graph_calls_started']+=1
            raw=interfaces.law_graph(interfaces.ctx,public,states,indices,oracle)
            counts['graph_calls_completed']+=1
            need(0<=raw['probability_sum_error_max']<2e-11,'unchanged original graph tolerance')
            converted={k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in raw.items()}
            law_refs[lawname]=writer.zipped(name+'/'+lawname+'_GRAPH.json.gz',converted)
        counts['graph_states']+=len(states);need(counts['graph_states']<=2796032,'full formal512 state cap')
        cases.append(dict(ordinal=row['ordinal'],case_id=name,split=row['split'],states=len(states),
            signature=row['signature'],proposal_slot=row['proposal_slot'],allowed=allowed_ref,laws=law_refs))
        counts['worlds_completed']+=1
    need(counts['worlds_completed']==512 and counts['graph_calls_started']==counts['graph_calls_completed']==1024
        and counts['Actor_calls']==0 and counts['entropy_started']==counts['entropy_returned']==1,'complete graph barrier before Actor')
    result=dict(complete=True,cases=cases,counts=counts.copy(),all_publics=public_ref,history=history,
        fixed_body_identities=body_evidence,source_identity=interfaces.source_identity)
    ref=writer.json('GRAPH_INDEX.json',result)
    return dict(complete=True,phase='generation',index=ref,worlds=512,states=counts['graph_states'],counts=counts.copy(),
        history=history,known_count=5520,next_known_count=6032,all_publics=public_ref,entropy=tape_ref,
        no_new_training=True,no_maxDP=True,probability_interface='original law_graph; max row-sum error <2e-11')
