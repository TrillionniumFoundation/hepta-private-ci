"""New source admission; historical native receipts are never reinterpreted."""
import ast
import json
from pathlib import Path
import re
import sys

def admit(root, lock, manifest, output, common):
    C=common
    root=Path(root);output=Path(output)
    before=C.census(root,manifest['files'])
    sources={name:root/path for name,path in lock['source_roles'].items()}
    repo=root/'repository'
    producer=repo/'tools/current_runtime/typed_overlap_training3476_v1'
    basis=C.module(producer/'basis-join3470.py','portable3478_original_join_basis')
    parser_path=producer/'basis-full-parser.py'
    checker_path=producer/'basis-source-checker.py'
    reports={}
    def report(name, value):
        reports[name]=C.save_report(output/'proofs'/(name+'.json.gz'),value)
    def agrees(raw, source, label):
        expected,_=C.read(source)
        C.need(raw==expected,'complete reconstructed source equality: '+label)
    # The existing physical-parent gate remains exact. It is inspected, never invoked.
    old_builder=producer/'build.py';builder_raw,_=C.read(old_builder)
    tree=ast.parse(builder_raw)
    definitions={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    C.need('parent_binding'in definitions and'main'in definitions,'original builder entrypoints')
    binding_calls=[n for n in ast.walk(definitions['main'])if isinstance(n,ast.Call)and isinstance(n.func,ast.Name)and n.func.id=='parent_binding']
    parent_calls=[n for n in ast.walk(definitions['parent_binding'])if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr=='bind']
    C.need(len(binding_calls)==2 and len(parent_calls)==1,'unchanged two physical ancestor admissions')
    blocker={'schema':'heptatorch.portable3478.original-physical-dependency-audit.v1','profile':'SOURCE_ONLY','builder':C.pin(builder_raw),'complete_original_builder_unchanged':True,'original_parent_calls_in_main':len(binding_calls),'original_reader_bind_calls':len(parent_calls),'original_parent_binding_definition':ast.get_source_segment(builder_raw.decode(),definitions['parent_binding']),'new_directory_parent_native_binding_status':'NOT_EXECUTED_NOT_TRANSFERRED','reason':'The old builder invokes the complete2962 physical reader before and after native construction. Its33 direct input list omits ancestral cold receipts, objects, binaries and their original physical path closure. The new source profile checks whole source inverses independently and does not claim the old native gate.'}
    report('original-physical-dependency',blocker)
    # Replay the exact2939 composer, including its complete2937->2895 byte inverses.
    p2939=repo/'tools/current_runtime/typed_view_public_state2937_v1/compose.py'
    m2939=C.module(p2939,'portable3478_original2939_composer')
    source2939,_=C.read(sources['typed2939']);funcs=m2939.functions(source2939)
    alias=funcs[m2939.ALIAS];old=alias.replace(('fn '+m2939.ALIAS+'(').encode(),('fn '+m2939.TARGET+'(').encode(),1)
    replacement=alias+funcs[m2939.TARGET]+funcs[m2939.HELPER]
    C.need(source2939.count(replacement)==1,'whole original2939 derivation block')
    parent2937=source2939.replace(replacement,old,1)
    C.need(C.pin(parent2937)==dict(bytes=m2939.PARENT_BYTES,sha256=m2939.PARENT_SHA256),'whole recovered2937 source')
    path2937=output/'generated/ancestors/source2937.hepta';C.save(path2937,parent2937)
    rebuilt,proof=m2939.compose(path2937);agrees(rebuilt,sources['typed2939'],'2939');report('original2939-through2895',proof)
    # Materialize each recovered typed ancestor using the unchanged inverse routines.
    ancestor_dir=p2939.parent
    previous=C.module(ancestor_dir/'basis-parent-composer.py','portable3478_original2937_composer')
    original_basis=C.module(ancestor_dir/'basis-ancestor-composer.py','portable3478_original2937_basis')
    text=parent2937.decode('ascii');f=previous.bodies(text,2937)
    suffix=''.join(f[name]for name in['leafdiv2934_span','leafdiv2934_normalize','leafdiv2934_previous_scatter'])
    C.need(text.endswith(suffix),'complete2937 suffix')
    recovered=previous.substitute(text[:-len(suffix)],f['leaflayout2849_scatter'],previous.rename(f['leafdiv2934_previous_scatter'],'leafdiv2934_previous_scatter','leaflayout2849_scatter'))
    ancestors=[recovered,*previous.ancestors(recovered,original_basis)]
    for label,text in zip(['2934','2929','2925','2912','2904','2895'],ancestors):
        raw=text.encode('ascii');C.need(C.pin(raw)==proof['ancestors'][label],'whole recovered ancestor '+label)
        C.save(output/'generated/ancestors'/('source'+label+'.hepta'),raw)
    # All newer typed composers execute their original full parser, SSA, arity and DAG checks.
    for count,parent_id,result_id in [(2954,'typed2939','typed2954'),(2960,'typed2954','source2960'),(2962,'source2960','source2962')]:
        path=repo/('tools/current_runtime/typed_leaf_overlap%d_v1/compose.py'%count)
        original=C.module(path,'portable_original_compose%d'%count)
        raw,proof=original.compose(sources[parent_id]);agrees(raw,sources[result_id],str(count));report('original%d-source'%count,proof)
    # Original training ancestry, both whole parents and every byte of the join are replayed.
    args={name:sources[name]for name in basis.PINS}
    args.update(checker=checker_path,parser=parser_path,producer=producer/'basis-join3470.py')
    source3470,proof,source3392,source2876=basis.compose(args)
    agrees(source3470,sources['source3470'],'3470');agrees(source3392,sources['training3392'],'3392');agrees(source2876,sources['common2876'],'2876')
    report('original3470-training-and-typed-ancestry',proof)
    c3476=C.module(root/'producers/compose3476.py','portable_original3476_composer')
    args={'left3470':sources['source3470'],'right2960':sources['source2960'],'base2954':sources['typed2954'],'training3392':sources['training3392'],'basis':producer/'basis-join3470.py','checker':checker_path,'parser':parser_path,'producer':root/'producers/compose3476.py'}
    source3476,proof,_=c3476.compose(args);agrees(source3476,sources['source3476'],'3476');report('original3476-whole-parents',proof)
    c3478=C.module(producer/'compose.py','portable_original3478_composer')
    args={'left3476':sources['source3476'],'right2962':sources['source2962'],'base2960':sources['source2960'],'training3392':sources['training3392'],'basis':producer/'basis-join3470.py','checker':checker_path,'parser':parser_path,'producer':producer/'compose.py'}
    source3478,proof,_=c3478.compose(args);agrees(source3478,sources['source3478'],'3478');report('original3478-whole-parents',proof)
    runtime=output/'generated/aggregate.hepta';C.save(runtime,source3478)
    # The fixed dense-support consumer checks all21 inputs and all3478 unit bodies/signatures.
    support=C.module(producer/'support-admission.py','portable_original3478_support')
    support_proof=support.bind(repo,root/'dense-support',runtime)
    C.need(support_proof['status']=='PASS_COMPLETE_DENSE_SUPPORT_INVERSES_AND_ALL3478_UNITS_SOURCE_ONLY','complete original dense-support source admission')
    C.need(support_proof['dense_partition_units']==30 and support_proof['original_object_limit']==64,'unchanged unit budget and exact dense population')
    report('original-dense-support',support_proof)
    # Produce ordinary Linux source inputs for a later, separately authorized native builder.
    partitioner=C.module(root/'dense-support'/support.PARTITION,'portable_original_dense_partitioner')
    rng,_=C.read(root/'dense-support'/support.RNG);owners,_=C.read(root/'dense-support'/support.OWNERS)
    units=partitioner.partition(source3478,rng,owners,'hiaoverlap3478')
    parsed=partitioner.build.parse_source(source3478)
    source_manifest={'schema':'heptatorch.complete-runtime-source.v1','name':'typed-leaf-overlap3478-v1','runtime':{'path':'runtime.hepta','sha256':C.pin(source3478)['sha256'],**{key:parsed[key]for key in('functions','blocks','instructions')}},'units':[{'name':name,'path':'units/'+name+'.hepta','sha256':C.pin(raw)['sha256']}for name,raw in units]}
    partition=output/'generated/partition';C.save(partition/'runtime.hepta',source3478)
    for name,raw in units:C.save(partition/'units'/(name+'.hepta'),raw)
    C.save(partition/'manifest.json',C.json_bytes(source_manifest))
    _,checked,summary=partitioner.build.check_sources(source_manifest,partition,partitioner.build.read_file)
    C.need(len(checked)==len(units)==30 and summary['complete_core_bodies_matched']==3478,'every physically materialized unit checked')
    need_units={row['name']:row['source']for row in support_proof['units']}
    C.need(set(need_units)==set(name for name,_ in units)and all(C.pin(raw)==need_units[name]for name,raw in units),'complete unit equality with independent original support consumer')
    report('physical-partition-source-only',{'schema':'heptatorch.portable3478.partition-source-only.v1','status':'PASS_ALL3478_BODIES_30_UNITS_SIGNATURES_AND_DAG_SOURCE_ONLY','summary':summary,'units':need_units,'compiler_executed':False})
    direct={}
    for old,row in lock['original33_inputs'].items():
        path=root/row['current_relative'];_,actual=C.read(path,row,row['current_mode'])
        direct[old]={'historical_path':old,'new_actual_input':actual,'complete_content_equal_to_original_fixed_input':True,'historical_inode_or_receipt_transferred':False}
    C.need(len(direct)==len({x['new_actual_input']['path']for x in direct.values()})==33,'all33 original physical roles mapped exactly once')
    after=C.census(root,manifest['files']);C.need(C.same(before,after),'entire new source closure unchanged through all original source consumers')
    # Deliberately no build.json or PASS_NATIVE_BUILD result is produced.
    future={'schema':'heptatorch.portable3478.unexecuted-native-recipe.v1','status':'NOT_EXECUTED_REQUIRES_NEW_NATIVE_PROFILE_AND_REVIEW','source_admission_only':True,'argv':[sys.executable,'-I','-S','-B',str(root/'dense-support/tools/current_runtime/linker_image16_v1/portable.py'),'--manifest',str(partition/'manifest.json'),'--source-root',str(partition),'--compiler',str(root/'toolchain/compiler'),'--linker',str(root/'toolchain/linker_image16'),'--output',str(output/'future-native')],'original_inner_deadlines_seconds':{'compose':1200,'partition':1200,'cold-native':1800,'native-tool':120},'original_disk_floor_bytes':21474836480,'historical_parent_binding_executed':False,'old_builder_or_qualification_modified':False,'native_qualification':None,'must_provide_separate_complete_cold_receipts_and_fresh_physical_reader':True}
    C.save(output/'unexecuted-native-recipe.json',C.json_bytes(future))
    return {'schema':'heptatorch.portable3478.full-source-admission.v1','profile':'SOURCE_ONLY','status':'PASS_COMPLETE_PORTABLE3478_SOURCE_ONLY','source':C.pin(source3478),'functions':3478,'original33_inputs':direct,'complete_source_input_count':len(before),'complete_source_inputs_before':before,'complete_source_inputs_after':after,'full_original_reports':reports,'materialized_units':30,'all_whole_source_inverses_recomputed':True,'all_original_parser_SSA_arity_DAG_and_external_signatures_checked':True,'all_new_physical_inputs_unchanged':True,'historical_parent_native_binding':'NOT_EXECUTED_NOT_TRANSFERRED','retained_bootstrap_tools_recompiled':False,'compiler_executed':False,'native_application_executed':False,'Torch_executed':False,'runtime_qualified':False,'qualification_transferred':False,'native_cold_or_double_cold_qualified':False,'original876_35_F64_qualified':False}
