"""Read/copy exact source, AST/compile, and static count arithmetic only."""
from pathlib import Path
import ast,hashlib,json,sys
ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parent
OLD=PROJECT/'ndu_text_block_owner_v2_runner/source'

def ident(path):
    raw=path.read_bytes()
    return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def once(path,raw):
    if path.exists():
        if path.read_bytes()!=raw:raise ValueError('Existing artifact differs: '+str(path))
    else:
        with path.open('xb') as f:f.write(raw)

def jout(path,value):
    once(path,(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())

def imports(path):
    tree=ast.parse(path.read_bytes(),filename=str(path))
    compile(tree,str(path),'exec',dont_inherit=True)
    result=set()
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):result.update(x.name.split('.')[0] for x in node.names)
        if isinstance(node,ast.ImportFrom) and node.module:result.add(node.module.split('.')[0])
    return sorted(result)

def main():
    new={p.stem:p for p in (ROOT/'source').glob('*.py')}
    pool={p.stem:p for p in (OLD/'vendor').glob('*.py')}
    pool.update(text_block=OLD/'original_t/text_block.py',
        natural400_objective_adaptive_actor_native=PROJECT/'root_adaptive_actor_published_v1/source/natural400_objective_adaptive_actor_native.py',
        natural400_terminal=PROJECT/'runtime_hia_learned_ndu_profile_v1/source/prior427/vendor_c0/legacy/natural400_terminal.py')
    queue=list(new)+['ndu_weighted_driver'];seen=set();mapping={};edges={};external=set()
    while queue:
        name=queue.pop()
        if name in seen:continue
        seen.add(name);path=new.get(name,pool.get(name))
        if path is None:
            if name=='numpy' or name in sys.stdlib_module_names:external.add(name);continue
            raise ValueError('Unresolved source module '+name)
        names=imports(path);edges[name]=names;queue.extend(names);mapping[name]=ident(path)
    vendor=ROOT/'vendor_flat';vendor.mkdir(exist_ok=True);preserved=[]
    for name in sorted(set(mapping)-set(new)):
        source=Path(mapping[name]['path']);dest=vendor/(name+'.py');once(dest,source.read_bytes())
        item=dict(mapping[name],module=name,destination=str(dest),destination_sha256=ident(dest)['sha256'])
        if item['destination_sha256']!=item['sha256']:raise ValueError('Inherited bytes changed')
        preserved.append(item)
    refs=[PROJECT/'root_adaptive_actor_published_v1/source/adaptive_actor_parameters.py',
        OLD/'research/tb2_contract.py',OLD/'research/tb2_objective.py',
        OLD/'bindings/ENVIRONMENT_LOCK.json',OLD/'bindings/NATIVE_ORIGIN.json',
        PROJECT/'root_portfolio_generator_models_v1/ALLOCATION_MODELS_ZH.md']
    pins={'schema':'ndu.modal4.complete-source-pins.v1','new_modules':[dict(ident(p),module=n) for n,p in sorted(new.items())],
        'inherited_modules':preserved,'import_edges':edges,'noncandidate_imports':sorted(external),
        'reference_only':[ident(p) for p in refs],'python_path_order':['source','vendor_flat'],
        'candidate_imports':0,'scientific_executions':0,
        'read_scope':'source/metadata only; no target/media/embedding/owner payload'}
    jout(ROOT/'SOURCE_PINS.json',pins)
    numeric=768+8000+6144;prefix=6+4*2+2;paid=8*(1+1+1+16+2+2)
    emission=24*(1+4+4+4)+2;score=24*(1+4+4)
    calls=2*(prefix+paid+emission+score)+1+2*(4+2)+(2+16)
    if calls!=1491:raise ValueError('Static count derivation')
    matrix={'scope':'source-derived successful path, not an executed result','N':2,'physical_states':18,
        'root_subsets_per_row':16,'signed_paid_per_row':8,'parameter_blocks':34,
        'new_parameters':{'T':4*94*17,'numeric':512*19,'drive':20,'critic':115},
        'total_parameters':829287+4*94*17+512*19+20+115,
        'multiply_expression':'1700278+4794*(k0+k1)','add_expression':'1789830+4794*(k0+k1)',
        'multiply_max':2*(19*3*numeric+40+115)+4794*8,
        'add_max':2*(20*3*numeric+80+115)+4794*8,'tanh':2*(3*numeric+40),'sigmoid':10,
        'input_initial':2,'readout_head4':18,'old_actor_kernel':16,'q_step':256,'actuators':24,
        'critic_policy':2,'bundles':48,'payloads':192,'serialize':192,
        'generation_decode_visible':192,'scoring_decode_visible':192,'exact_hard_rewards':48,
        'native_LINEARIZE':8,'native_VJP':0,'global_VJP':0,'FD':0,'compile_runs':0,'encoder':0,
        'Recorder_calls_components':{'root_direct_critic_per_row':prefix,'paid_per_row':paid,
            'emit_per_row':emission,'score_per_row':score,'target_reader_boundary':1,
            'objective_per_cohort':12,'context_per_cohort':18},'Recorder_calls':calls,
        'separate_ledger_required':'target-reader IO/decode and native protocol',
        'scalar_scope':'explicit new loops only; old ops,validation,SHA,copies,stencils also consume real work'}
    jout(ROOT/'STATIC_OPERATION_COUNTS.json',matrix)
    report={'status':'SOURCE_IDENTITY_AST_COMPILE_ONLY_PASS','new_python':len(new),
        'inherited_python':len(preserved),'total_AST_compile_only':len(new)+len(preserved),
        'static_interpreter':sys.version,'candidate_imports':0,'models_codecs_native_targets_FD_VJP':0,
        'source_pins':ident(ROOT/'SOURCE_PINS.json'),'counts':ident(ROOT/'STATIC_OPERATION_COUNTS.json')}
    jout(ROOT/'STATIC_REPORT.json',report)
    print(json.dumps({'status':report['status'],'new_python':len(new),'inherited_python':len(preserved),
        'report':ident(ROOT/'STATIC_REPORT.json')},sort_keys=True))

if __name__=='__main__':main()
