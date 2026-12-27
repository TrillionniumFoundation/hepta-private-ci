"""Explicit saved identity-qualification inheritance; no worker/model call."""
import ast
from pathlib import Path
from host_wire import checked,parse,descriptor,canonical,write

OLD_DECLARATION=" 'worker_extension','worker_attach_leaf_bars','worker_flatten_gradient','worker_merge_check')"
NEW_DECLARATION=""" 'worker_extension','worker_attach_leaf_bars','worker_flatten_gradient','worker_merge_check',
 # Original constructors now run inside the metered caller. The old nine-tree
 # qualifier restored these three owners before installing its Patch.
 'input_owner','head_owner','walsh_initial_owner')"""
OLD_COUNTS="('walsh_initial_pullback',1),('input_pullback',1),('memory_admit',8),('decode',8)):"
NEW_COUNTS="""('walsh_initial_pullback',1),('input_pullback',1),('memory_admit',8),('decode',8),
                            ('worker_owner',1),('input_owner',1),('head_owner',1),
                            ('walsh_initial_owner',1),('readout_owner',1),('learned_core_owner',1)):"""

def _function(raw,name):
    text=raw.decode('utf8');tree=ast.parse(text)
    found=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name]
    if len(found)!=1:raise ValueError('Unique inherited parent-limit function')
    return ast.get_source_segment(text,found[0]).encode()

def admit(source,output,plan,current_manifest):
    source=Path(source);record=plan['runtime_identity_source_inheritance']
    oldraw=checked(source/'provenance/QUALIFIED_WORKER_MANIFEST.original.json',record['worker_manifest'],1<<20)
    old=parse(oldraw);oldrows={r['path']:{k:r[k] for k in ('bytes','sha256')} for r in old['members']}
    newrows={r['path']:{k:r[k] for k in ('bytes','sha256')} for r in current_manifest['members']}
    if set(oldrows)!=set(newrows) or len(oldrows)!=225:
        raise ValueError('Same complete original worker member domain')
    changed=sorted(n for n in oldrows if oldrows[n]!=newrows[n])
    if changed!=['python/worker_ndu.py']:
        raise ValueError('Only the frozen constructor-hook caller revision is inherited')
    before=checked(source/'provenance/WORKER_NDU.original.py',oldrows['python/worker_ndu.py'],1<<20)
    after=checked(Path(plan['worker_source_root'])/'python/worker_ndu.py',newrows['python/worker_ndu.py'],1<<20)
    expected=before.decode()
    for oldtext,newtext in ((OLD_DECLARATION,NEW_DECLARATION),(OLD_COUNTS,NEW_COUNTS)):
        if expected.count(oldtext)!=1:raise ValueError('Unique exact caller revision location')
        expected=expected.replace(oldtext,newtext)
    if expected.encode()!=after:raise ValueError('Caller differs beyond the exact hook/count revision')
    oldhost=checked(source/'provenance/QUALIFIED_HOST_MANIFEST.original.json',record['host_manifest'],1<<20)
    host=parse(oldhost)
    oldrun=checked(source/'provenance/QUALIFIED_RUN_DISPATCH.original.py',host['files']['run_dispatch.py'],1<<20)
    newrun=(source/'run_dispatch.py').read_bytes()
    functions={}
    for name in ('dispatch_environment','child_limits','validation_child_limits'):
        a,b=_function(oldrun,name),_function(newrun,name)
        if a!=b:raise ValueError('Qualified parent environment/limit function changed: '+name)
        functions[name]=descriptor(a)
    row={'schema':'ndu.runtime-parent-qualification.source-inheritance.v1',
        'prior_worker_manifest':descriptor(oldraw),'prior_host_manifest':descriptor(oldhost),
        'current_worker_manifest':plan['worker_manifest'],'changed_worker_members':changed,
        'unchanged_worker_members':224,'worker_driver_Rust_and_all_science_unchanged':True,
        'qualified_parent_functions':functions,'exact_two_caller_replacements':True,
        'old_actual_result_is_not_claimed_to_have_current_source_manifest':True,
        'new_model_native_FD_VJP_calls':0,'authority':'DENY_ALL'}
    write(Path(output)/'RUNTIME_IDENTITY_SOURCE_INHERITANCE.json',canonical(row))
    return row
