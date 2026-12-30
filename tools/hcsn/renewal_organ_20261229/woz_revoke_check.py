"""Synthetic checks of support, ordering, explicit erasure and rollback limits."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import json
import sqlite3
import subprocess
import sys

import hia_q38 as h
import woz_system as parent
import woz_system_core as base
import woz_revoke_core as g
import woz_revoke as rev

HERE=Path(__file__).resolve().parent
DEP=Path(h.__file__).resolve().parent
check=g.need
A='Book a hotel on Monday for 3 people for 2 nights.'
B='A train on the same day for the same group.'
C='A train on Monday for 3 people.'
D='A restaurant on Monday for 3 people at 7 pm.'
NEGATIVES=(
 'Do not cancel the hotel booking.',
 'Cancel my hotel?', 'Please cancel it.', 'Cancel the hotel and the train.',
 'Can you cancel my hotel booking?', 'Yes, cancel my hotel reservation.',
 'I was going to cancel the hotel.', 'Never cancel the restaurant.',
 'Switch to the train.', 'Switch from hotel to hotel.', 'Clear the train nights.',
 'Cancel the restaurant ticket.', 'I will cancel the hotel tomorrow.',
 'Please reopen everything.', 'Cancel my hotel. Actually, wait.',
 'Cancel my ho\\ntel.', 'Erase restaurant day or time.', 'Expire hotel scope?',
 'I need a train.', 'A hotel room for 2.', 'A table for the same party.')


def state(fields,ctx=2,blocked=0):
    roots=tuple((1<<(k//3)) if fields[k] else 0 for k in g.COPY)
    return g.pack(base.pack(fields,ctx),blocked,roots)


def projected(body):
    raw,closed,roots=g.unpack(body)
    slots,ctx=base.unpack(raw)
    return slots,ctx,closed,roots


def phrase_tests(engine):
    tally=Counter()
    tests=(
       ('Please cancel the hotel booking.',g.CANCEL,1),
       ('Cancel my train tickets!',g.CANCEL,2),('cancel a hotel',None,0),
       ('Clear the hotel date.',g.ERASE,3),('erase my restaurant time',g.ERASE,2),
       ('Reopen my hotel stay.',g.UNSEAL,5),
       ('Reopen train scope',g.REOPEN,2),('Expire the restaurant scope.',g.EXPIRE,0),
       ('Switch from the hotel to my train.',g.SWITCH,5))
    for s,k,index in tests:
        want=None if k is None else g.control(k,index)
        check(rev.command(s)==want,'syntax')
        tally['known_directives']+=int(k is not None)
    for s in NEGATIVES:
        check(rev.command(s) is None,'unexpected scope command')
        tally['no_erasure_grammar']+=1
    for p in range(24):
        plain=parent.System(engine)
        guarded=rev.Revocable(engine)
        for s in (A,B,'Three.',C,'Sunday.',D,*NEGATIVES):
            a=plain.turn(s,parent.exemplar(p))
            b=guarded.turn(s,parent.exemplar(p))
            check(a==b and plain.raw==g.unpack(guarded.body)[0] and guarded.status=='parent',
                  'parent divergence without a boundary')
            tally['parent_equivalent']+=1
    return tally


def exhaustive(engine):
    # Every closed-slot map and every individual close or release.
    masks=0
    for closed in range(256):
        old=tuple(0 if (closed>>k)&1 else 1 for k in range(8))
        body=state(old,blocked=closed)
        for k in range(8):
            for action in (g.ERASE,g.UNSEAL):
                nxt,_=g.consume(engine,body,g.control(action,k))
                slots,ctx,bits,roots=projected(nxt)
                closed2=closed | (1<<k) if action==g.ERASE else closed & ~(1<<k)
                want=tuple(0 if (closed2>>j)&1 else old[j] for j in range(8))
                check(ctx==2 and bits==closed2 and slots==want,'mask or collateral damage')
                masks+=1
    # Every target, every alternative-support set, every revoked-source set.
    # Some local combinations are conservative overapproximations of histories.
    provenance=0
    for group in g.GROUPS:
        for k in group:
            for support,removed in product(range(8),repeat=2):
                f=[0]*8
                f[k]=int(bool(support))
                roots=[0]*6
                roots[g.COPY.index(k)]=support
                kill=sum(1<<key for j,key in enumerate(group) if removed>>j&1)
                out,closed,rest=g.project(engine,tuple(f),0,tuple(roots),kill)
                remaining=0 if kill>>k&1 else support&~removed
                check(out[k]==int(bool(remaining)) and rest[g.COPY.index(k)]==remaining
                      and closed==kill,'support subtraction')
                provenance+=1
    # Coupled counterfactuals. Only the hidden field value varies. Holding
    # context and the surviving evidence fixed gives the same full capsule.
    comparisons=0
    for group in g.GROUPS:
        for key,origin in product(group,repeat=2):
            common=None
            for v in range(1,8 if group==g.GROUPS[0] else 9):
                f=[0]*8
                f[key]=v
                roots=[0]*6
                roots[g.COPY.index(key)]=1<<(origin//3)
                body=g.pack(base.pack(tuple(f),2),0,tuple(roots))
                after,_=g.consume(engine,body,g.control(g.ERASE,origin))
                if common is not None:
                    check(common==after,'erased value survived')
                    comparisons+=1
                common=after
    # Non-zero donors that disagree must not be collapsed into a false source.
    copies=0
    for group in g.GROUPS:
        for target in range(3):
            k=group[target]
            method=rev.DOM[target]
            phrase='same day' if group==g.GROUPS[0] else 'same group'
            for triple in product((0,1,2),repeat=3):
                fields=[0]*8
                for j,index in enumerate(group):
                    fields[index]=triple[j]
                body=state(tuple(fields))
                new,_=g.consume(engine,body,rev.request(method+' for the '+phrase))
                row,_,closed,roots=projected(new)
                available=[j for j in range(3) if j!=target and triple[j]]
                values={triple[j] for j in available}
                if len(values)==1:
                    value=next(iter(values))
                    mask=sum(1<<j for j in available)
                else:
                    value=triple[target]
                    mask=(1<<target) if value else 0
                check((row[k],roots[g.COPY.index(k)])==(value,mask),'copy support')
                copies+=1
    return dict(mask_actions=masks,support_subsets=provenance,erasure_equalities=comparisons,
                live_copy_combinations=copies)


def timelines(engine):
    first=rev.Revocable(engine)
    first.turn(A)
    linked=first.split()
    direct=first.split()
    linked.turn(B)
    direct.turn(C)
    old=g.unpack(linked.body)[0]
    check(old==g.unpack(direct.body)[0] and linked.body!=direct.body,'legacy collision')
    check(linked.expire('hotel')=={},'propagation')
    check(direct.expire('hotel')=={'train-day':'monday','train-bookpeople':'3'},'independent facts')
    check(first.split(True).body==g.ZERO,'empty')
    # Reassert the same values literally after a copy; support must change.
    reaffirm=first.split()
    reaffirm.turn(B)
    reaffirm.turn(C)
    check(reaffirm.expire('hotel')==rev.visible(direct.body),'unchanged numeric reassertion')
    # Two independent matching sources. A copy survives exactly one revocation.
    both=first.split()
    both.turn(D)
    both.turn(B)
    keep=both.expire('hotel')
    check(keep['train-day']=='monday' and keep['train-bookpeople']=='3','independent support')
    check(both.expire('restaurant')=={},'last support removed')
    r=rev.Revocable(engine)
    r.turn(D)
    r.turn(A)
    before=r.body
    r.turn('Switch from train to restaurant.')
    check(r.status=='unbound_switch' and before==r.body,'unbound switch')
    row=r.turn('Switch from hotel to train.')
    check(row=={'restaurant-bookday':'monday','restaurant-bookpeople':'3','restaurant-booktime':'19:00'},
          'unrelated fields preserved')
    row=r.turn('Two.','How many people?')
    check(row['train-bookpeople']=='2','switch destination')
    row=r.turn('Three.','How many guests for the hotel?')
    check(not any(k.startswith('hotel-') for k in row),'prior hint')
    r.turn('Hotel for 5 guests on Monday for 4 nights.')
    check(rev.visible(r.body)==row,'sealed domain')
    r.turn('Reopen hotel scope.')
    check(rev.visible(r.body)==row,'no resurrection')
    row=r.turn('Hotel for five guests on Friday for two nights.')
    check(row['hotel-bookpeople']=='5','fresh direct')
    r.turn('Clear hotel date.')
    row=r.turn('Hotel on Monday.')
    check('hotel-bookday' not in row and row['hotel-bookstay']=='2','local restriction')
    old_model=parent.System(engine)
    old_model.turn(A,'')
    stale=old_model.turn('Cancel my hotel booking.','')
    protected=rev.Revocable(engine)
    protected.turn(A)
    check(protected.turn('Cancel my hotel booking.')=={} and bool(stale),'explicit cancel')
    check(protected.turn('For 4 people.','How many guests for the hotel?')=={},'post-cancel short')
    # Deliberately document the grammar's limited recall.
    missed=rev.Revocable(engine)
    missed.turn(A)
    alias='I would like you to cancel my hotel reservation.'
    check(missed.turn(alias)==stale and missed.status=='parent','out-of-grammar cancellation')
    return dict(same_parent_different_required_revocation=True,alternate_support_survives=True,
                unbound_switch_rejected=True,prior_hint_blocked=True,cancel_parent_retains=True,
                long_cancellation_missed=True,unaffected_hot_fork_retains=bool(rev.visible(first.body)))


def recover(engine):
    with TemporaryDirectory(dir=HERE) as d:
        db=str(Path(d)/'roles.sqlite')
        con=sqlite3.connect(db)
        journal=g.Journal(engine,con)
        old=rev.request(A)
        copy=rev.request(B)
        retire=g.control(g.EXPIRE,1)
        restore=g.control(g.REOPEN,1)
        check(journal.accept(1,old)=='parent' and journal.accept(2,copy)=='parent','seed')
        past=journal.current()
        # Fail before commit on this local synthetic table only.
        con.execute("CREATE TEMP TRIGGER fail_write BEFORE UPDATE ON offline_woz_state BEGIN SELECT RAISE(ABORT,'cut'); END")
        try:
            journal.accept(3,retire)
        except sqlite3.IntegrityError:
            check(journal.current()==past,'torn state')
        else:
            raise ValueError('missing synthetic cut')
        con.close()
        # A second isolated process commits. Intentionally do not receive a
        # receipt from it. The replaying parent has to inspect the durable row.
        child=(
            'import sqlite3,sys;sys.path[:0]='+repr([str(HERE),str(DEP)])+
            ';import hia_q38 as h,woz_revoke_core as g;'
            'con=sqlite3.connect(sys.argv[1]);'
            'j=g.Journal(h.CarryNative(),con);j.accept(3,g.control(g.EXPIRE,1));con.close()')
        subprocess.run([sys.executable,'-I','-B','-c',child,db],check=True,timeout=60,cwd=HERE)
        con=sqlite3.connect(db)
        journal=g.Journal(engine,con)
        durable=journal.current()
        check(durable[0]==3 and rev.visible(durable[1])=={},'unacknowledged persistence')
        for i,p in ((1,old),(2,copy),(3,retire),(3,restore),(2,restore),(5,restore)):
            status=journal.accept(i,p)
            check(status==('old' if i<=3 else 'gap') and journal.current()==durable,'sequence barrier')
        journal.accept(4,old)
        check(rev.visible(journal.current()[1])=={},'restamped before open')
        journal.accept(5,restore)
        check(rev.visible(journal.current()[1])=={} and journal.accept(1,old)=='old','after reopen')
        # Counterexample: a producer presenting the same payload with a valid
        # new sequence AFTER reopening is indistinguishable from a fresh request.
        journal.accept(6,old)
        check(bool(rev.visible(journal.current()[1])),'trusted producer limit')
        con.close()
        check(bool(rev.visible(past[1])),'whole-store rollback limit')
        return dict(before_commit_rolled_back=True,independent_child_commit_recovered=True,
                    old_or_gap_rejections=7,restamped_closed_blocked=True,
                    restamped_after_reopen_reaccepted=True,old_full_snapshot_still_readable=True)


def main():
    native=h.CarryNative()
    receipt=dict(synthetic_only=True,service_actions=0,engine=native.backend,
                 mask_layers=len(g.PROGRAM),weight_sha256=g.NET,
                 grammar=phrase_tests(native),finite=exhaustive(native),timelines=timelines(native),
                 restart=recover(native))
    asm=h.CarryAssembly()
    check(receipt['timelines']==timelines(asm),'assembly parity')
    receipt['parent_native_calls']=native.calls
    receipt['source_calls']=asm.calls
    receipt['pins']={p.name:sha256(p.read_bytes()).hexdigest() for p in (
        Path(__file__),Path(g.__file__),Path(rev.__file__),Path(base.__file__),Path(parent.__file__))}
    print(json.dumps(receipt,indent=2,sort_keys=True))


if __name__=='__main__':
    main()
