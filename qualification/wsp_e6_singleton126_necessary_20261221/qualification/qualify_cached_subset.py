"""Synthetic full-input joins, cached components and bounded receipt controls."""
import ast, copy, json, shutil, struct, subprocess, sys, time
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'source'))
import durable, dual_bound_math as proof, result_contract, singleton_rows


def main():
    durable.checks_enabled()
    protocol=json.loads((ROOT/'qualification/PROTOCOL_FROZEN.json').read_bytes())
    for name,item in protocol['source_pins'].items():
        ast.parse(durable.checked(dict(item,path=str(ROOT/'source'/name))))
    durable.checked(dict(protocol['qualification_source'],path=str(Path(__file__))))
    output=ROOT/'qualification/execution_v1';output.mkdir()
    cpu,wall=time.process_time(),time.monotonic()
    def group(target,old,e6,legal):
        return dict(key=bytes(384)+bytes(legal)+bytes(16),target=target,old=old,e6=e6,rows=[])
    records=dict(groups=[group(1,1,4,[1,1,0,0,1,0]),group(2,2,1,[1,1,1,0,0,0]),
                        group(1,1,1,[1,1,0,0,0,0]),group(4,4,1,[1,1,0,0,1,1])])
    masks=bytes([2,6,2,16])
    mapping=[(0,1,0,1),(0,1,4,0),(1,2,0,1),(1,2,1,1),(2,1,0,1),(3,4,1,1)]
    raw=b''.join(struct.pack('<4I',*row) for row in mapping)
    selected=singleton_rows.selected_groups(records,masks,2)
    specs,coverage=singleton_rows.bind_original_mapping(records,selected,raw,6,2)
    assert selected==[0,3] and coverage['selected_comparisons']==5
    assert [r['active_index'] for r in specs[0]]==[0,1]
    assert [r['active_index'] for r in specs[3]]==[None,5,None]
    invalid=[]
    operations=[('wrong_target',lambda:singleton_rows.selected_groups(records,bytes([1,6,2,16]),2)),
        ('empty_mask',lambda:singleton_rows.selected_groups(records,bytes([0,6,2,16]),2)),
        ('illegal_mask',lambda:singleton_rows.selected_groups(records,bytes([32,6,2,16]),2)),
        ('wrong_count',lambda:singleton_rows.selected_groups(records,masks,3)),
        ('truncated_mapping',lambda:singleton_rows.bind_original_mapping(records,selected,raw[:-16],6,2)),
        ('changed_strict',lambda:singleton_rows.bind_original_mapping(records,selected,struct.pack('<4I',0,1,0,0)+raw[16:],6,2)),
        ('changed_order',lambda:singleton_rows.bind_original_mapping(records,selected,raw[16:32]+raw[:16]+raw[32:],6,2))]
    for name,operation in operations:
        try:operation();raise AssertionError('invalid join must fail')
        except ValueError as exc:invalid.append(dict(case=name,rejection=str(exc)))
    durable.save(output/'SYNTHETIC_JOIN.json',dict(selected=selected,mapping=mapping,group_specs=specs,coverage=coverage,invalid=invalid))
    old=[F(1)]+[F(0)]*146;new=[F(0)]*147
    products=proof.add_form(new,[F(1)]+[F(0)]*48,[F(2),F(0),F(0)])
    assert products==49 and new==[F(2)]+[F(0)]*146 and old==[F(1)]+[F(0)]*146
    combined=[a+b for a,b in zip(old,new)];math_cases=[]
    for name,c,d,expected in [('box_conflict',combined,F(4),[True,False,False]),
                             ('not_proven',combined,F(0),[False,False,False]),
                             ('zero_row',[F(0)]*147,F(1),[True,True,True])]:
        checks,_=proof.support_checks(c,d,[F(0)]*147,F(1),F(16),[F(0)]*147,[F(0)]*147)
        assert [checks[k]['contradiction'] for k in ('box_only','R4_only','fixed_dual_split')]==expected
        math_cases.append(dict(case=name,checks=checks))
    durable.save(output/'SYNTHETIC_CACHE_COMPOSITION.json',dict(products=products,cases=math_cases))
    spec=dict(selected_group_count=126)
    counts=dict(necessary_analysis_started=1,necessary_analysis_completed=1,
        complete_group_load_started=1,complete_group_load_completed=1,metadata_rows_joined=76984,
        complete_input_groups=48139,full_safe_masks_validated=48139,original_active_mapping_rows=63733,
        original_constant_mapping_rows=72756,cached_old_Fraction_values=445,original_parent_F64_Fraction_checks=147,
        selected_groups=126,selected_group_checks_started=126,selected_group_checks_completed=126,
        selected_H49_Fraction_values=6174,selected_terminal_Fraction_values=252,
        support_check_batches_started=1,support_check_batches_completed=1,support_checks_completed=3,
        support_center_products=147,support_norm_products=294,selected_comparisons=400,
        selected_active_rows_started=300,selected_active_rows_completed=300,selected_constant_rows_checked=100,
        selected_strict_rows=200,saved_dual_words_decoded=300,new_rhs_products=300,new_coefficient_products=18522)
    good=dict(scientific_completed=True,exit_code=0,counts=counts,strict_support_contradiction=True,
        status='EXACT_SINGLETON126_NECESSARY_DOMAIN_EXCLUDED',support_checks={
            'box_only':{'contradiction':True},'R4_only':{'contradiction':False},'fixed_dual_split':{'contradiction':False}})
    assert result_contract.inspect_result(good,spec)==(True,[])
    inconclusive=copy.deepcopy(good)
    inconclusive.update(strict_support_contradiction=False,status='FIXED_SAVED_MULTIPLIER_NOT_PROVEN')
    inconclusive['support_checks']['box_only']['contradiction']=False
    assert result_contract.inspect_result(inconclusive,spec)==(True,[])
    durable.save(output/'VALID_NOT_PROVEN_RESULT.json',inconclusive)
    mutations=[('bool_count','counts.selected_groups',True),('negative_count','counts.new_rhs_products',-1),
        ('string_completion','scientific_completed','true'),('bool_exit','exit_code',False),
        ('missing_cache','counts.cached_old_Fraction_values',None),('wrong_map','counts.original_active_mapping_rows',1),
        ('partial_block','counts.new_coefficient_products',18521),('nonbool_proof','strict_support_contradiction',1),
        ('wrong_pair_sum','counts.selected_constant_rows_checked',101),('bad_status','status','PASS'),
        ('nonbool_support','support_checks.box_only.contradiction',1),('unmatched_intent','counts.extra_started',1)]
    schema=[]
    for name,key,value in mutations:
        item=copy.deepcopy(good);parts=key.split('.');target=item
        for part in parts[:-1]:target=target[part]
        target[parts[-1]]=value
        try:
            complete,unmatched=result_contract.inspect_result(item,spec)
            assert not complete or unmatched
            outcome='unknown_by_unmatched_intent'
        except ValueError as exc:outcome='rejected: '+str(exc)
        schema.append(dict(case=name,input=item,outcome=outcome))
    durable.save(output/'SCHEMA_CASES.json',schema)
    receipts=[]
    for name,malformed in [('valid',False),('bool_count',True)]:
        case=output/name;source=case/'source';source.mkdir(parents=True);value=copy.deepcopy(good)
        if malformed:value['counts']['selected_groups']=True
        for filename in ('run_scientific_once.py','durable.py','result_contract.py'):
            shutil.copyfile(ROOT/'source'/filename,source/filename)
        fake="import json,sys\nfrom pathlib import Path\nvalue="+repr(value)+"\n(Path(sys.argv[2])/'RESULT_PUBLIC.json').write_text(json.dumps(value)+'\\n')\n"
        (source/'analyze_singleton_necessary.py').write_text(fake)
        child_protocol=dict(spec,review_complete=True,automatic_retry=False,stage='singleton126_necessary_cached_dual',
            scientific_key='synthetic-cached-subset-'+name,maximum_solver_calls=0,maximum_candidates=0,shared_inputs={},
            output=str(case/'execution'),resource=dict(cpu_seconds=2,wall_seconds=5,memory_bytes=268435456,max_artifact_bytes=1048576),
            source_pins={p.name:durable.pin(p.read_bytes()) for p in source.glob('*.py')})
        pp=case/'PROTOCOL.json';durable.save(pp,child_protocol)
        child=subprocess.run([sys.executable,str(source/'run_scientific_once.py'),str(pp)],capture_output=True,timeout=15)
        durable.write_bytes(case/'STDOUT.log',child.stdout);durable.write_bytes(case/'STDERR.log',child.stderr)
        assert child.returncode==0
        receipt=json.loads((case/'execution/PARENT_RECEIPT.json').read_bytes())
        assert receipt['child_reaped'] is True and receipt['exit_code']==0
        expected='unknown_partial_bounded_by_durable_intents_and_protocol' if malformed else 'complete_result_and_durable_intents'
        assert receipt['work_accounting']==expected;receipts.append(dict(case=name,accounting=expected))
    for name,item in protocol['source_pins'].items():durable.checked(dict(item,path=str(ROOT/'source'/name)))
    result=dict(status='PASS_SYNTHETIC_CACHED_SUBSET_QUALIFICATION',valid_selection_join_case=1,
        invalid_selection_or_join_cases=len(invalid),synthetic_cached_support_cases=3,
        malformed_schema_cases=len(schema),positive_schema_cases=2,bounded_fake_children=2,receipts=receipts,
        actual_scientific_input_reads=0,actual_weighted_rows_or_norm_evaluations=0,
        new_solver_model_head_Actor_DP_candidate_calls=0,
        qualification_parent_cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall)
    durable.save(output/'RESULT.json',result);print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
