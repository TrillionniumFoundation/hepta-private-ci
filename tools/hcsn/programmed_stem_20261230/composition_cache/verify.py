"""Re-evaluate every original task and counterfactual. No external actions."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
from threading import Event
import json

from lineage import Family,Key,Entry,Table,HERE,BASE,stamp,require
from check import CACHE,SOURCE,decode,fingerprint
from reference import generated,invalid,reference


def panel():
    union={}
    for name,identity in SOURCE['files'].items():
        inputs,gold,_=decode(CACHE/name,identity)
        for x,y in zip(inputs,gold):
            require(union.setdefault(x,y)==y)
    require(len(union)==17123)
    return tuple(union),tuple(union.values())


def must_refuse(fn):
    try:
        fn()
    except ValueError:
        return True
    raise AssertionError('operation should have been rejected')


def project(rows,correspondence):
    return tuple(tuple(correspondence.get(v,v) for v in row) for row in rows)


def compare(engine,revision,inputs,expected,original):
    reply,audit=engine.run(inputs,at=revision)
    require(reply.output==expected)
    again,cached=engine.run(inputs,at=revision)
    require(again==reply and cached['hia_lerp_calls']==0)
    return dict(version=revision.version,parent=revision.parent,depth=revision.depth,
        weights=revision.weights,compiler=revision.compiler,correct=len(inputs),
        changed=sum(a!=b for a,b in zip(reply.output,original)),output=fingerprint(reply.output),
        first_lerp_calls=audit['hia_lerp_calls'],repeat_lerp_calls=cached['hia_lerp_calls'])


def negative_checks(engine,root,child,sibling):
    other=Family('other')
    twin=Family('task')
    portable=Family('task',arm='f64')
    request=['jump twice after run','walk and look']
    answer,_=engine.run(request)
    require(engine.receive(answer,request)==answer.output)
    key=Key(root,(3,9))
    value=('I_JUMP','I_JUMP')
    record=Entry(key,value,stamp(key,value))
    require(Table.valid(key,record)==value)
    require(engine._bank.get(key)==(True,value))
    alter=lambda k:Table.valid(key,replace(record,key=k))
    bad={
        'foreign_read':lambda:other.run(request,at=root),
        'same_named_other_instance':lambda:twin.run(request,at=root),
        'foreign_fork':lambda:other.fork(root,'run','look'),
        'foreign_publish':lambda:other.publish(other.head(),child),
        'foreign_receive':lambda:other.receive(answer,request),
        'clone_ticket':lambda:engine.receive(replace(answer,ticket=replace(answer.ticket)),request),
        'query_order':lambda:engine.receive(answer,request[::-1]),
        'query_bytes':lambda:engine.receive(answer,[request[0]+' ',request[1]]),
        'result_change':lambda:engine.receive(replace(answer,output=answer.output[::-1]),request),
        'token_order':lambda:alter(Key(root,(9,3))),
        'token_substitution':lambda:alter(Key(root,(3,10))),
        'entry_version':lambda:alter(Key(child,key.tokens)),
        'entry_sibling':lambda:alter(Key(sibling,key.tokens)),
        'entry_recipient':lambda:alter(Key(other.head().revision,key.tokens)),
        'entry_value':lambda:Table.valid(key,replace(record,result=('I_WALK',))),
        'entry_tag':lambda:Table.valid(key,replace(record,tag='0'*64)),
        'altered_version':lambda:engine.run(request,at=replace(root,version=child.version)),
        'altered_weights':lambda:engine.run(request,at=replace(root,weights=child.weights)),
        'altered_semantics':lambda:engine.run(request,at=replace(root,compiler=portable.head().revision.compiler)),
        'illegal_edit':lambda:engine.fork(root,'thrice','walk')
    }
    require(portable.head().revision.weights==root.weights and portable.head().revision.compiler!=root.compiler)
    return [name for name,fn in bad.items() if must_refuse(fn)]


def race():
    # Both clauses and the rest of the batch depend on jump. Pause immediately after the
    # first numeric result lookup, before the connective and second clause are read.
    env=Family('race',limit=2)
    t=env.head()
    target=env.fork(t.revision,'jump','look')
    texts=['jump twice and jump around right','run after jump thrice',
           'jump and walk after jump opposite left']*32
    expected=tuple(map(reference,texts))
    changed=project(expected,{'I_JUMP':'I_LOOK'})
    ready=Event()
    resume=Event()
    def midway():
        ready.set()
        require(resume.wait(timeout=60))
    with ThreadPoolExecutor(max_workers=4) as pool:
        previous=pool.submit(env.run,texts,_pause=midway)
        require(ready.wait(timeout=60))
        try:
            new=env.publish(t,target)
            reads=[pool.submit(env.run,texts) for _ in range(3)]
            current=[p.result(timeout=60)[0] for p in reads]
        finally:
            resume.set()
        old=previous.result(timeout=60)[0]
    require(old.ticket is t and old.output==expected)
    require(all(row.ticket is new and env.receive(row,texts)==changed for row in current))
    require(must_refuse(lambda:env.receive(old,texts)))
    require(len(env._bank._rows)<=2)
    return dict(threads=4,before_rows=len(texts),after_rows=3*len(texts),lru_limit=2,
                mixed=0,old_receive_rejected=True,old_digest=fingerprint(expected),new_digest=fingerprint(changed))


def main():
    texts,base=panel()
    env=Family('task')
    t0=env.head()
    r=t0.revision
    a=env.fork(r,'jump','look')
    b=env.fork(r,'jump','run')
    a2=env.fork(a,'run','walk')
    a3=env.fork(a2,'walk','jump')
    rows={'source':compare(env,r,texts,base,base)}
    before,_=env.run(texts)
    first=project(base,{'I_JUMP':'I_LOOK'})
    second=project(first,{'I_RUN':'I_WALK'})
    # The last edit targets only source WALK, not RUN that currently maps into WALK.
    third=project(base,{'I_JUMP':'I_LOOK','I_RUN':'I_WALK','I_WALK':'I_JUMP'})
    sibling=project(base,{'I_JUMP':'I_RUN'})
    rejected=negative_checks(env,r,a,b)
    rows['sibling']=compare(env,b,texts,sibling,base)
    t1=env.publish(t0,a)
    rows['first']=compare(env,a,texts,first,base)
    require(rows['first']['changed']==7706)
    require(must_refuse(lambda:env.publish(t0,b)))
    require(must_refuse(lambda:env.publish(t1,b)))
    require(must_refuse(lambda:env.rollback(t1,b)))
    require(must_refuse(lambda:env.receive(before,texts)))
    t2=env.publish(t1,a2)
    rows['second']=compare(env,a2,texts,second,base)
    t3=env.publish(t2,a3)
    rows['third']=compare(env,a3,texts,third,base)
    t4=env.rollback(t3,a)
    rows['partial_rollback']=compare(env,t4.revision,texts,first,base)
    t5=env.rollback(t4,r)
    rows['full_rollback']=compare(env,t5.revision,texts,base,base)
    require(t5.revision.weights==r.weights and t5.revision.version!=r.version)
    require(must_refuse(lambda:env.receive(before,texts)))
    require(must_refuse(lambda:env.publish(t0,b)))
    require(env.run(texts,at=b)[0].output==sibling)
    restored,_=env.run(texts)
    require(env.receive(restored,texts)==base)
    extra={}
    for name,commands in generated():
        actual=env.run(commands)[0].output
        require(actual==tuple(map(reference,commands)))
        extra[name]=len(commands)
    malformed=[s for s in invalid() if type(s) is str]
    require(all(y is None for y in env.run(malformed)[0].output))
    require(must_refuse(lambda:env.run([None])) and must_refuse(lambda:env.run([7])))
    return dict(schema='hepta.composition-cache.v1',authority='DENY_ALL',external_actions=0,
        source_sha256={n:sha256((HERE/n).read_bytes()).hexdigest() for n in ('lineage.py','verify.py')},
        upstream_sha256={n:sha256((BASE/n).read_bytes()).hexdigest() for n in ('FREEZE.json','EDIT.json')},
        populations=rows,cache_checks_rejected=rejected,rollback_to_equal_weights_rejects_old_reply=True,
        wrong_parent_rejected=True,sibling_rollback_rejected=True,stale_publish_rejected=True,
        reference_extensions=extra,invalid_rejected=len(malformed)+2,concurrent=race())


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=2))
