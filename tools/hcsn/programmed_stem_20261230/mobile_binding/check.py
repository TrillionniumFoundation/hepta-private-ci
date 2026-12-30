"""Association and indistinguishability tests using a desktop Java scorer, no device."""
from hashlib import sha256
from random import Random
import json
import tempfile

from host import collect, require, tickets, MAX_OPEN, DEADLINE
from scorer import HERE,PINS,compile_sensor,materials,schedule,independent


def wire_panel(panel,plan,shuffle):
    contexts={}
    stream=[]
    for ticket,signals in zip(plan,panel):
        owner,events=collect(ticket,signals)
        contexts[owner.request]=owner
        stream.extend(events)
    require(len(contexts)==MAX_OPEN and len(stream)==3*MAX_OPEN)
    if shuffle is not None:
        Random(shuffle).shuffle(stream)
    trace=sha256()
    for pos,event in enumerate(stream):
        now=1010+pos//1000
        trace.update(event.seal())
        require(contexts[event.request].receive(event,now)=='received')
    ready=[]
    for owner in contexts.values():
        status,batch=owner.ready(1050)
        require(status=='ready' and len(batch)==3)
        ready.append(batch)
    return ready,list(contexts.values()),trace.hexdigest()


def fuse(p,o,v):
    return tuple(a if a==b==c and a>=0 else -1 for a,b,c in zip(p,o,v))


def classify(ready,owners,predict,independent_scores,order):
    # The private wrapper retains the inverse event association across a synchronous call.
    callbacks=[e for batch in ready for e in batch]
    if order is not None:
        Random(order).shuffle(callbacks)
    outputs=predict(callbacks)
    by_handle={}
    for e,answer in zip(callbacks,outputs):
        require(answer==independent_scores[e.mode,e.payload])
        require(e.handle not in by_handle)
        by_handle[e.handle]=answer
    votes=[]
    for owner,original in zip(owners,ready):
        status,batch=owner.release(1060)
        require(status=='released' and original==batch)
        require(owner.release(1061)==('closed',None))
        votes.append(tuple(by_handle[e.handle] for e in batch))
    consensus=[fuse(*v) for v in votes]
    return votes,consensus


def accepted(result):
    return [sum(v[k]>=0 for v in result) for k in range(4)]


def sha(data):
    return sha256(data).hexdigest()


def reception_checks(panel,plan):
    counts={}
    def check(test,value):
        require(value)
        counts[test]=counts.get(test,0)+1
    for i,(x,ticket) in enumerate(zip(panel,plan)):
        owner,events=collect(ticket,x)
        _,other=collect(plan[i-1],panel[i-1])
        source=events[1]
        foreign=other[1]
        check('wrong_request',owner.receive(foreign,1010)=='request')
        check('old_epoch',owner.receive(source._replace(generation=0),1010)=='epoch')
        check('redirected_foreign_handle',owner.receive(foreign._replace(request=source.request),1010)=='handle')
        check('wrong_modality',owner.receive(source._replace(mode=2),1010)=='handle')
        check('future_stamp',owner.receive(source._replace(tick=1011),1010)=='time')
        changed=bytes([source.payload[0]^1])+source.payload[1:]
        check('payload_changed_after_seal',owner.receive(source._replace(payload=changed),1010)=='seal')
        check('pending_with_two',owner.receive(events[2],1010)=='received' and
              owner.receive(events[0],1010)=='received' and owner.release(1010)==('pending',None))
        check('duplicate_before_release',owner.receive(events[0],1011)=='duplicate')
        check('complete_before_deadline',owner.receive(source,1099)=='received' and owner.release(1099)[0]=='released')
        check('replay_after_release',owner.receive(source,1099)=='closed' and owner.release(1099)==('closed',None))
        check('revocation_after_release_has_no_undo',owner.revoke(1099)=='closed')

        owner,events=collect(ticket,x)
        require(owner.receive(events[0],1010)=='received')
        check('revoked_partial',owner.revoke(1011)=='revoked' and owner.receive(events[1],1012)=='revoked')
        owner,events=collect(ticket,x)
        require(all(owner.receive(e,1010)=='received' for e in events))
        require(owner.ready(1010)[0]=='ready')
        check('revoked_after_last_before_release',owner.revoke(1011)=='revoked' and owner.release(1012)==('revoked',None))

        owner,events=collect(ticket,x)
        require(all(owner.receive(e,1010)=='received' for e in events[:2]))
        check('last_packet_at_deadline',owner.receive(events[2],DEADLINE)=='expired')
        owner,events=collect(ticket,x)
        require(all(owner.receive(e,1010)=='received' for e in events))
        require(owner.ready(1010)[0]=='ready')
        check('release_at_deadline',owner.release(DEADLINE)==('expired',None))
        owner,events=collect(ticket,x)
        require(owner.receive(events[1],1010)=='received')
        check('clock_regression',owner.receive(events[0],1009)=='clock')
        owner,events=collect(ticket,x,(1001,1004,1003))
        require(all(owner.receive(e,1010)=='received' for e in events))
        check('reported_skew_three',owner.release(1011)==('skew',None))
        owner,events=collect(ticket,x)
        require(owner.receive(source,1010)=='received')
        check('reused_epoch_and_handles_admit_replay',source==events[1])
        # Only the epoch changes. A prior sealed event stays incompatible.
        new,events=collect((ticket[0]+1,ticket[1],ticket[2]),x)
        check('fresh_epoch_blocks_prior_message',new.receive(source,1010)=='epoch')
    require(len(counts)==19 and set(counts.values())=={len(panel)})
    return counts


def run():
    # The association plan depends only on batch capacity and a fixed synthetic epoch.
    plan=tickets(MAX_OPEN,907001,1)
    alternate=tickets(MAX_OPEN,907002,2)
    weights,pools=materials()
    panel=schedule(pools)
    scores=independent(weights,pools)
    direct,direct_owners,_=wire_panel(panel,plan,None)
    mixed,mixed_owners,trace=wire_panel(panel,plan,5123)
    fresh,fresh_owners,fresh_trace=wire_panel(panel,alternate,7732)
    require(mixed==direct and fresh_trace!=trace)
    checks=reception_checks(panel,plan)

    # Two acquisition worlds. In the second, the optical sensor silently reports
    # the previous trigger's cached payload as fresh. Index -1 is the warm-up event.
    n=len(panel)
    real_b=[(x[0],panel[(i+1)%n][1],x[2]) for i,x in enumerate(panel)]
    delivered_b=[(x[0],real_b[i-1][1],x[2]) for i,x in enumerate(real_b)]
    differences=[a[1]!=b[1] for a,b in zip(panel,real_b)]
    fake,fake_owners,trace_b=wire_panel(delivered_b,plan,5123)
    require(any(differences) and trace_b==trace and fake==mixed)

    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        from pathlib import Path
        predict,source=compile_sensor(Path(tmp),weights)
        votes,consensus=classify(direct,direct_owners,predict,scores,None)
        require(classify(mixed,mixed_owners,predict,scores,8221)==(votes,consensus))
        require(classify(fresh,fresh_owners,predict,scores,8453)==(votes,consensus))
        require(classify(fake,fake_owners,predict,scores,8221)==(votes,consensus))

    # A naive local batch-offset join has no request binding. It takes another
    # request's optical prediction. Some wrong combinations still agree.
    naive=[fuse(v[0],votes[i-1][1],v[2]) for i,v in enumerate(votes)]
    changed=[x for x,different in zip(consensus,differences) if different]
    require(all(k>0 for k in accepted(naive)) and all(k>0 for k in accepted(changed)))
    histogram=[[sum(row[k]==digit for row in consensus) for digit in range(10)] for k in range(4)]
    return dict(schema='hepta.lab.mobile-binding.v1',authority='DENY_ALL',external_actions=0,
        device_runs=0,synthetic_time=True,source_pins=PINS,generated_java_sha256=source,
        model_input_fields=['mode','q24_vector'],answer_file_opened=False,
        source_vectors=[len(pool) for pool in pools],distinct_sensor_records=len(scores),
        cartesian_requests=n,events_per_run=3*n,independent_jvm_runs=4,
        four_prefix_decisions_compared=4*4*3*n,arrival_reordering_invariant=True,
        independent_ticket_and_prediction_order_invariant=True,controls=checks,
        consensus_per_k=accepted(consensus),conflicts_per_k=[n-c for c in accepted(consensus)],
        consensus_by_output=histogram,unbound_wrong_request_consensus_per_k=accepted(naive),
        hidden_retime=dict(reported_trace_sha256=trace,alternative_trace_sha256=trace_b,
            equal_all_events=True,equal_all_predictions=True,
            different_underlying_optical_vectors=sum(differences),consensus_on_changed_per_k=accepted(changed)),
        votes_sha256=sha(bytes(x+1 for triple in votes for v in triple for x in v)),
        consensus_sha256=sha(bytes(x+1 for row in consensus for x in row)))


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2))
