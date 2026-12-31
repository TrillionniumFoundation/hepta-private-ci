"""Independent synthetic algebra, retention, and finite-budget controls."""
from dataclasses import replace
from fractions import Fraction as F
from itertools import permutations
import random
from affine_exact import Budget,Line,Rejected,BudgetRejected
from ledger_model import Removal,canonical_json,state_wire,message_wire
from envelope_ledger import empty,prepare_batch,apply,join,query,ContextRejected,ConflictRejected
from ledger_codec import restore_state,restore_message
from qualification_common import (context,invoke,normalize,check_columns,active_raw,
                                  expect_unchanged,snapshot,COUNTS)


def normalization_examples():
    examples=[
        ((F(0),F(1)),[]),
        ((F(-2),F(1)),[Line(F(-1),F(0))]),
        ((F(0),F(1)),[Line(F(1),F(2)),Line(F(2),F(2)),Line(F(2),F(2))]),
        ((F(0),F(1)),[Line(F(0),F(-1))]),
        ((F(-1),F(1)),[Line(F(0),F(1)),Line(F(0),F(-1)),Line(F(0),F(0))]),
        ((F(1,4),F(1)),[Line(F(0),F(1)),Line(F(1),F(-1)),Line(F(1,2),F(0))]),
        ((F(-5),F(-2)),[Line(F(1,2),F(-1)),Line(F(-4),F(1))]),
        ((F(-1),F(-1)),[Line(F(2),F(-3)),Line(F(8),F(3))]),
        ((F(1),F(1)),[Line(F(-2),F(1))]),
        ((F(-2),F(1)),[Line(F(0),F(1)),Line(F(0),F(-1)),Line(F(1),F(0))])]
    for domain,lines in examples:
        result=normalize(lines,domain)
        check_columns((result,),(lines,),context(domain))
    interior=normalize(examples[4][1],examples[4][0])
    assert len(interior)==2 and all(segment.beta!=0 for segment in interior)
    endpoint=normalize(examples[3][1],examples[3][0])
    assert len(endpoint)==1 and endpoint[0].alpha==endpoint[0].beta==0
    return dict(cases=len(examples),isolated_tie_lines_removed=True,negative_and_singleton_domains=True)


def canonical_permutations():
    ctx=context()
    lines=[Line(F(0),F(0)),Line(F(0),F(1)),Line(F(1),F(-1)),Line(F(1,2),F(0)),Line(F(0),F(1))]
    reference=None
    total=0
    for perm in permutations(lines):
        batch=invoke(prepare_batch,ctx,'canon','node-a',(perm,))
        if reference is None:reference=batch
        assert batch==reference
        total+=1
    check_columns(reference.columns,(lines,),ctx)
    return dict(list_permutations=total,canonical_payloads_equal=True,duplicate_lines_deduplicated=True)


def seeded_oracle_cases():
    rng=random.Random(20261231)
    domains=[(F(-3),F(1)),(F(-1,2),F(1,2)),(F(0),F(0)),(F(1),F(1)),(F(-5),F(-2)),(F(1,4),F(1))]
    records=[]
    for index in range(16):
        columns=1+index%3
        ctx=context(domains[index%len(domains)],columns)
        raw=tuple(tuple(Line(F(rng.randint(-9,9),rng.randint(1,7)),F(rng.randint(-9,9),rng.randint(1,7)))
                        for _ in range(index%8)) for _ in range(columns))
        batch=invoke(prepare_batch,ctx,'seed-'+str(index),'node-seed',raw)
        state=invoke(apply,invoke(empty,ctx),batch)
        check_columns(batch.columns,raw,ctx)
        check_columns(state.visible,raw,ctx)
        restored=invoke(restore_state,state_wire(state))
        assert restored==state
        records.append(dict(index=index,columns=columns,lines_per_column=index%8,
                            retained_segments=sum(map(len,batch.columns))))
    return dict(cases=len(records),details=records)


def retention_and_tombstones():
    ctx=context()
    raws={'a':((Line(F(2),F(0)),Line(F(1,2),F(0))),),
          'b':((Line(F(1),F(0)),),),'q':((Line(F(2),F(0)),),)}
    batches={tag:invoke(prepare_batch,ctx,tag,'node-'+tag,raw) for tag,raw in raws.items()}
    state=invoke(empty,ctx)
    for tag in ('a','b','q'):state=invoke(apply,state,batches[tag])
    state=invoke(apply,state,Removal(ctx,'a'))
    assert invoke(query,state,F(1,2))==(F(2),)
    state=invoke(apply,state,Removal(ctx,'q'))
    assert invoke(query,state,F(1,2))==(F(1),)
    check_columns(state.visible,active_raw(state,raws),ctx)
    delayed=invoke(apply,invoke(empty,ctx),Removal(ctx,'a'))
    delayed=invoke(apply,delayed,batches['a'])
    assert invoke(query,delayed,F(1,2))==(F(0),)
    assert invoke(apply,delayed,batches['a'])==delayed
    assert invoke(apply,delayed,Removal(ctx,'a'))==delayed
    fresh=invoke(prepare_batch,ctx,'a-new','node-a',raws['a'])
    revived=invoke(apply,delayed,fresh)
    assert invoke(query,revived,F(1,2))==(F(2),)
    return dict(hidden_other_batch_restored=True,duplicate_value_source_preserved=True,
                late_old_addition_stays_removed=True,new_tag_required_for_restoration=True,
                removed_additions_permanently_retained=len(delayed.additions))


def operation_permutations_and_join():
    ctx=context()
    raws={'a':((Line(F(0),F(1)),),),'b':((Line(F(1),F(-1)),),),'c':((Line(F(3,4),F(0)),),)}
    batches={tag:invoke(prepare_batch,ctx,tag,'node-'+tag,raw) for tag,raw in raws.items()}
    messages=[batches['a'],batches['b'],batches['c'],Removal(ctx,'a'),batches['a']]
    target=None
    sequences=0
    for sequence in permutations(messages):
        state=invoke(empty,ctx)
        for message in sequence:state=invoke(apply,state,message)
        if target is None:target=state
        assert state==target
        sequences+=1
    check_columns(target.visible,active_raw(target,raws),ctx)
    x=invoke(apply,invoke(apply,invoke(empty,ctx),batches['a']),Removal(ctx,'c'))
    y=invoke(apply,invoke(empty,ctx),batches['b'])
    z=invoke(apply,invoke(apply,invoke(empty,ctx),batches['c']),Removal(ctx,'a'))
    joined=None
    joins=0
    for a,b,c in permutations((x,y,z)):
        left=invoke(join,invoke(join,a,b),c)
        right=invoke(join,a,invoke(join,b,c))
        assert left==right
        if joined is None:joined=left
        assert left==joined and invoke(join,left,left)==left
        joins+=2
    check_columns(joined.visible,active_raw(joined,raws),ctx)
    return dict(message_list_permutations=sequences,associative_groupings=joins,
                idempotent_state_joins=6,qualified_context_has_sufficient_budget=True)


def conflicts_and_contexts():
    ctx=context()
    raw=((Line(F(2),F(0)),Line(F(1),F(0))),)
    batch=invoke(prepare_batch,ctx,'tag','node',raw)
    state=invoke(apply,invoke(empty,ctx),batch)
    changed=invoke(prepare_batch,ctx,'tag','node',((Line(F(2),F(0)),Line(F(1,2),F(0))),))
    assert changed.columns==batch.columns and changed.raw_sha256!=batch.raw_sha256
    expect_unchanged(state,apply,state,changed,expected=ConflictRejected)
    removed=invoke(apply,state,Removal(ctx,'tag'))
    expect_unchanged(removed,apply,removed,changed,expected=ConflictRejected)
    foreign=invoke(apply,invoke(empty,ctx),changed)
    expect_unchanged(state,join,state,foreign,expected=ConflictRejected)
    mismatches=[]
    for key in ('parent_sha256','basis_sha256','constraint_mapping_sha256','storage_semantics_sha256','strict_audit_sha256'):
        ids=dict(ctx.identities);ids[key]='f'*64
        mismatches.append(replace(ctx,identities=tuple(sorted(ids.items()))))
    mismatches.extend((replace(ctx,rows=(7,)),replace(ctx,domain=(F(-1),F(1))),
                       replace(ctx,budget=replace(ctx.budget,max_additions=127))))
    for otherctx in mismatches:
        message=invoke(prepare_batch,otherctx,'other','node',((Line(F(1),F(0)),),))
        expect_unchanged(state,apply,state,message,expected=ContextRejected)
        otherstate=invoke(empty,otherctx)
        expect_unchanged(state,join,state,otherstate,expected=ContextRejected)
    return dict(payload_conflicts=3,context_variants=len(mismatches),context_rejections=2*len(mismatches),
                hidden_raw_line_change_detected=True)


def domain_change_counterexample():
    old=context((F(1,2),F(1)))
    new=context((F(1,4),F(1)))
    raw=((Line(F(1,2),F(-1)),),)
    batch=invoke(prepare_batch,old,'old','node',raw)
    assert len(batch.columns[0])==1 and batch.columns[0][0].alpha==batch.columns[0][0].beta==0
    state=invoke(empty,new)
    expect_unchanged(state,apply,state,batch,expected=ContextRejected)
    rebuilt=invoke(prepare_batch,new,'new','node',raw)
    assert rebuilt.columns[0][0].alpha+rebuilt.columns[0][0].beta*F(1,4)==F(1,4)
    check_columns(rebuilt.columns,raw,new)
    return dict(old_summary_at_new_left='0',true_raw_value_at_new_left='1/4',domain_extension_rejected=True)


def finite_budget_controls():
    ctx=context(budget=Budget(max_global_segments_per_column=1))
    raws={'a':((Line(F(0),F(1)),),),'b':((Line(F(1),F(-1)),),),'c':((Line(F(2),F(0)),),)}
    batches={tag:invoke(prepare_batch,ctx,tag,'node',raw) for tag,raw in raws.items()}
    first=invoke(apply,invoke(empty,ctx),batches['a'])
    rejected=expect_unchanged(first,apply,first,batches['b'],expected=BudgetRejected)
    assert 'segment cap' in rejected['error']
    after_c=invoke(apply,first,batches['c'])
    complete=invoke(apply,after_c,batches['b'])
    check_columns(complete.visible,active_raw(complete,raws),ctx)
    assert len(complete.visible[0])==1
    small=context(budget=Budget(max_additions=1))
    one=invoke(prepare_batch,small,'one','node',((Line(F(1),F(0)),),))
    two=invoke(prepare_batch,small,'two','node',((Line(F(2),F(0)),),))
    old=invoke(apply,invoke(apply,invoke(empty,small),one),Removal(small,'one'))
    expect_unchanged(old,apply,old,two,expected=BudgetRejected)
    tombctx=context(budget=Budget(max_tombstones=1))
    tomb=invoke(apply,invoke(empty,tombctx),Removal(tombctx,'unknown-a'))
    expect_unchanged(tomb,apply,tomb,Removal(tombctx,'unknown-b'),expected=BudgetRejected)
    unionctx=context(budget=Budget(max_union_lines_per_column=1))
    crossed=invoke(prepare_batch,unionctx,'crossed','node',(raws['a'][0]+raws['b'][0],))
    blank=invoke(empty,unionctx)
    expect_unchanged(blank,apply,blank,crossed,expected=BudgetRejected)
    roomy=context()
    baseline=invoke(empty,roomy)
    bound=len(snapshot(baseline))+64
    bytectx=replace(roomy,budget=replace(roomy.budget,max_state_bytes=bound))
    blank=invoke(empty,bytectx)
    big=invoke(prepare_batch,bytectx,'new-batch','node',((Line(F(2),F(0)),),))
    expect_unchanged(blank,apply,blank,big,expected=BudgetRejected)
    workctx=context(budget=Budget(max_work_units=80))
    blank=invoke(empty,workctx)
    workbatch=invoke(prepare_batch,workctx,'work','node',((Line(F(2),F(0)),),))
    worktrace=expect_unchanged(blank,apply,blank,workbatch,expected=BudgetRejected)
    assert worktrace['work']['units_attempted']==81
    bitctx=context(budget=Budget(max_fraction_bits=32))
    blank=invoke(empty,bitctx)
    near=((Line(F(0),F(1,2**30-1)),Line(F(0),F(1,2**30+1))),)
    bittrace=expect_unchanged(blank,prepare_batch,bitctx,'bit','node',near,expected=BudgetRejected)
    assert bittrace['work']['maximum_fraction_bits_observed']>32
    multictx=context(columns=2,budget=Budget(max_global_segments_per_column=1))
    ma=invoke(prepare_batch,multictx,'a','node',(raws['a'][0],raws['a'][0]))
    mb=invoke(prepare_batch,multictx,'b','node',(raws['c'][0],raws['b'][0]))
    prior=invoke(apply,invoke(empty,multictx),ma)
    multi=expect_unchanged(prior,apply,prior,mb,expected=BudgetRejected)
    assert multi['work']['state_assembly_attempted']==multi['work']['state_assembly_completed']+1
    payloadctx=context(budget=Budget(max_payload_bytes=1024))
    prior=invoke(empty,payloadctx)
    expect_unchanged(prior,prepare_batch,payloadctx,'large','node',raws['c'],expected=BudgetRejected)
    rawctx=context(budget=Budget(max_raw_bytes=1))
    prior=invoke(empty,rawctx)
    expect_unchanged(prior,prepare_batch,rawctx,'raw','node',raws['c'],expected=BudgetRejected)
    return dict(budget_rejections=10,segment_order_counterexample=True,
                failed_prefix_preserved=True,later_explicit_retry_count=1,
                all_arrival_orders_guaranteed=False,work_failure=worktrace,bit_failure=bittrace,
                later_column_rejection_atomic=True,multicolumn_failure=multi)


def codec_controls():
    ctx=context()
    batch=invoke(prepare_batch,ctx,'one','node',((Line(F(2),F(0)),),))
    state=invoke(apply,invoke(empty,ctx),batch)
    assert invoke(restore_state,state_wire(state))==state
    assert invoke(restore_message,message_wire(batch),ctx)==batch
    malformed=message_wire(batch)
    malformed['payload']['columns'][0][0][0]=['2','2']
    expect_unchanged(state,restore_message,malformed,ctx)
    negative_zero=message_wire(batch)
    negative_zero['payload']['columns'][0][0][3]=['-0','1']
    expect_unchanged(state,restore_message,negative_zero,ctx)
    altered=state_wire(state)
    altered['visible'][0][0][2]=['9','1']
    expect_unchanged(state,restore_state,altered)
    unknown=message_wire(batch);unknown['kind']='delete-individual-line'
    expect_unchanged(state,restore_message,unknown,ctx)
    proposal=message_wire(batch);proposal['payload']['optimal_u']=['1','2']
    expect_unchanged(state,restore_message,proposal,ctx)
    return dict(valid_roundtrips=2,malformed_or_forged_rejections=5,local_optimum_payload_rejected=True)


SECTIONS=[('normalization_examples',normalization_examples),('canonical_permutations',canonical_permutations),
          ('seeded_direct_max_oracles',seeded_oracle_cases),('retention_and_tombstones',retention_and_tombstones),
          ('message_permutations_and_join',operation_permutations_and_join),('conflicts_and_contexts',conflicts_and_contexts),
          ('domain_extension_counterexample',domain_change_counterexample),('finite_budget_controls',finite_budget_controls),
          ('strict_codec_controls',codec_controls)]
