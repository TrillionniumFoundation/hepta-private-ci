"""Bind restored fixed241 assets and the new producer before any Actor call."""
from pathlib import Path
import gzip,hashlib,importlib.util,json,os,sys

ROOT=Path('/tmp/wsp0b80-epoch241-rog-v1')
SHARED=Path('/tmp/wsp0b80-neuron-recovery-rog-20261221')
FRESH=ROOT/'fresh64';SOURCE=ROOT/'original_source';FIXED=SHARED/'fixed177';DEV=SHARED/'development'
sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location('epoch241_runner_definition',ROOT/'run.py')
R=importlib.util.module_from_spec(spec);spec.loader.exec_module(R)
need=R.need;pin=R.pin;file_pin=R.file_pin;jb=R.jb

def save(path,value):
    raw=jb(value)
    with Path(path).open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return pin(raw)

def disk(path,expected=None,zipped=False):
    path=Path(path);actual=file_pin(path)
    if expected is not None:need(actual=={k:expected[k] for k in ('bytes','sha256')},'selected original pin '+str(path))
    return {'path':str(path),'pin':actual,'gzip':zipped}

def member(path,entry,expected):
    return {'path':str(path),'entry':entry,'pin':expected,'gzip':entry.endswith('.gz')}

def suffixes(rows):
    return {'/'.join(Path(r['path']).parts[-2:]):r for r in rows}

def main():
    import numpy as np
    reader=R.Reader()
    sha_paths=json.loads((SHARED/'SHA_PATHS.json').read_bytes())
    index_path=FIXED/'reproduction/INPUT_INDEX.json';index=json.loads(index_path.read_bytes())
    need(file_pin(index_path)=={'bytes':433462,'sha256':'02d2274631b4430857d068bda0bb626809cf54b3fd580a6a15551943ee28a935'},'original177 index')
    world_archive=FIXED/'assets/eeebbd0138dba41d2e0d197e66aad6e896e48d393054e8dfa5ef460e8e2a7e67.bin'
    e6_archive=FIXED/'assets/9e88158d8df3ad057a1ebaccff02de5b23053913a139187c275e623b78a3adfe.bin'
    need(file_pin(world_archive)=={'bytes':9645767,'sha256':world_archive.stem},'fixed original177 world archive')
    need(file_pin(e6_archive)=={'bytes':32723568,'sha256':e6_archive.stem},'fixed original177 E6 archive')
    fixed_manifest=FIXED/'reproduction/OUTPUT_MANIFEST.json'
    fixed_outputs=suffixes(json.loads(fixed_manifest.read_bytes()))
    dev_manifest=DEV/'actual/qualification/OUTPUT_MANIFEST.json'
    dev_outputs=suffixes(json.loads(dev_manifest.read_bytes()))
    def resolved(record,zipped=False):
        return disk(sha_paths[record['sha256']],record,zipped)
    cases=[]
    for c in index['cases']:
        prefix=str(c['ordinal']).zfill(3)+'_'+c['case_id']
        history={'e6':{'actions':member(e6_archive,c['e6_actions_entry'],c['e6_actions_pin']),
            'forward':member(e6_archive,c['e6_forward_entry'],c['e6_forward_pin']),
            'values':{law:member(e6_archive,v['entry'],v['pin']) for law,v in c['e6_values'].items()}},
            'r3':{'actions':resolved(c['r3_actions_pin']),
                'values':{law:resolved(v['pin'],True) for law,v in c['r3_values'].items()},'forward':None}}
        for arm in ('lp_linf','bp_relu','bp_linear'):
            history[arm]={'actions':resolved(dev_outputs[prefix+'/'+arm+'_ACTIONS.u8']),
                'q6':resolved(dev_outputs[prefix+'/'+arm+'_Q6.f64le.gz'],True),
                'values':{law:resolved(dev_outputs[prefix+'/'+arm+'_'+law+'_VALUES.json.gz'],True) for law in ('independent','learned')}}
        cases.append({'ordinal':len(cases),'output_name':'development_'+str(c['ordinal']).zfill(3),
            'group':'development177','split':c['stratum'],'case_id':c['case_id'],'states':c['states'],
            'world':member(world_archive,c['world_entry'],c['world_pin']),
            'historical_x85':resolved(fixed_outputs[prefix+'/X85.f64le.gz'],True),'history':history})
    fresh_manifest=FRESH/'actual/OUTPUT_MANIFEST.json'
    fresh_outputs={r['name']:r for r in json.loads(fresh_manifest.read_bytes())}
    fresh_summaries=json.loads((FRESH/'actual/ALL_CASE_SUMMARIES.json').read_bytes())
    def fresh_ref(name):return disk(FRESH/'actual'/name,fresh_outputs[name],name.endswith('.gz'))
    for c in fresh_summaries:
        prefix='world_'+str(c['world']).zfill(2)+'/'
        history={}
        for arm in ('e6','r3','lp_linf','bp_relu','bp_linear'):
            history[arm]={'actions':fresh_ref(prefix+arm+'_ACTIONS.u8'),
                'values':{law:fresh_ref(prefix+arm+'_'+law+'_VALUES.json.gz') for law in ('independent','learned')}}
            if arm in ('e6','r3'):history[arm]['forward']=fresh_ref(prefix+arm+'_FORWARD50.f64le.gz')
            else:history[arm]['q6']=fresh_ref(prefix+arm+'_Q6.f64le.gz')
        cases.append({'ordinal':len(cases),'output_name':'previous_validation_'+str(c['world']).zfill(3),
            'group':'previous_validation64','split':c['split'],'case_id':'previous_fresh64_'+str(c['world']).zfill(2),
            'states':c['states'],'world':fresh_ref(prefix+'INPUTS.json.gz'),
            'historical_x85':fresh_ref(prefix+'E6_X85.f64le.gz'),'history':history})
    need(len(cases)==241 and sum(c['states'] for c in cases)==105400,'exact fixed241 axes')
    refs=0
    for c in cases:
        world=json.loads(reader.unpack(c['world']));need(len(world['states'])==len(world['masks'])==c['states'],'original world axis')
        targets=[c['world'],c['historical_x85']]
        for arm in c['history'].values():
            targets.append(arm['actions']);targets.extend(arm['values'].values())
            targets.extend(arm[k] for k in ('forward','q6') if arm.get(k))
        for ref in targets:reader.raw(ref);refs+=1
    reader.close()
    interface=R.module(SOURCE/'source/fresh_interfaces.py','epoch241_preparation_interfaces')
    context=interface.load_interfaces(np,SOURCE)
    numeric=R.profile(np)
    profile_path=ROOT/'NUMERIC_PROFILE.json';save(profile_path,numeric)
    input_path=ROOT/'INPUT_MANIFEST.json'
    save(input_path,{'schema':'fixed241-original-world-and-history-references-v1','cases':cases,
        'scope':'All241 already exposed. Fixed graphs and historical references; no resampling or fitting.'})
    models={a:str(FRESH/'reproduction/inputs'/(a+'.json.gz')) for a in ('e6','r3')}
    parameters={a:str(FRESH/'reproduction/inputs'/(a+'_PARAMETERS.f64le')) for a in ('lp_linf','bp_relu','bp_linear')}
    paths=[ROOT/'run.py',ROOT/'prepare.py',profile_path,input_path,index_path,fixed_manifest,dev_manifest,
        fresh_manifest,FRESH/'actual/ALL_CASE_SUMMARIES.json',FRESH/'actual/RESULT.json',
        FRESH/'reproduction/NUMERIC_PROFILE.json',world_archive,e6_archive,SOURCE/'SOURCE_IDENTITY.json',
        SOURCE/'source/fresh_interfaces.py',FRESH/'dependencies/value_core.py',FRESH/'dependencies/residual_gate_core.py']
    original_identity=json.loads((SOURCE/'SOURCE_IDENTITY.json').read_bytes())
    for name,identity in original_identity['files'].items():
        path=SOURCE/name;need(file_pin(path)==identity,'original source closure '+name);paths.append(path)
    paths.extend(map(Path,models.values()));paths.extend(map(Path,parameters.values()))
    inputs={str(path):file_pin(path) for path in paths}
    protocol={'schema':'same-new-epoch-fixed241-replay-v1','event':'wsp0b80-rog-fixed241-epoch-replay-20261221-v1',
        'claim':'Historical-result recheck in one new numerical epoch; not a new fresh trial or old-host bitwise reproduction claim.',
        'primary_question':'Do original177 development and already-exposed64 validation outcomes persist under one common producer?',
        'cohorts':{'development177':177,'previous_validation64':64,'previous_validation64_iid':32,'previous_validation64_ood':32},
        'fixed_states':105400,'source_root':str(SOURCE),'interfaces':str(SOURCE/'source/fresh_interfaces.py'),
        'gate_core':str(FRESH/'dependencies/residual_gate_core.py'),'value_core':str(FRESH/'dependencies/value_core.py'),
        'numeric_profile':str(profile_path),'input_manifest':str(input_path),'models':models,'parameters':parameters,
        'inputs':inputs,'output':str(ROOT/'output'),
        'caps':{'worlds':241,'states':105400,'actor_calls':210800,'gate_calls':316200,'DP_passes':2410,
            'wall_seconds':900,'output_bytes':536870912,'memory_max_bytes':1073741824,'cpu_quota_percent':100},
        'expected_cost':'One CPU, approximately5–10minutes; wall cap900s. Complete event; no early rejection, training, random worlds, or parameter selection.',
        'order':'Verify complete241 references before any Actor; all5 arms one process; profile checked at cohort boundaries and end.',
        'quality':'Exact fixed-law all-state/root deltas vs currentE6/currentR3; LP also vs bothBP. Historical same-arm comparison separate.',
        'numeric_diagnostics':'Uncompressed F64 word diffs/witnesses Q,belief,logit,mass,bank,X85; action diffs and exact state/root value diffs.',
        'historical_R3_full_forward_availability':{'development177':0,'previous_validation64':64,
            'limitation':'Original177 R3 actions/values exist; full forward absent from supplied fixed index. New fullR3 forward saved.'},
        'data_generation_calls':0,'entropy_calls':0,'fit_calls':0,'parameter_modifications':0,'no_fresh_population_claim':True,
        'cost_scope':'Exhaustive Actor/gate/DP/I-O verification, not deployment latency or registered NDU.',
        'source_packages':{'development':{'bytes':65373067,'sha256':'f202fb81f1707f7d42e0c3fae8dea48bec0a16e1480d21f1ceb5679a71c9848f'},
            'previous_validation':{'bytes':16552775,'sha256':'78992f33b2e59c1b79c6142e08e624ff8e9d2b23b2b9e6a55a601dd1d0130cd1'}}}
    protocol_path=ROOT/'PROTOCOL.json';identity=save(protocol_path,protocol)
    receipt={'prepared':True,'protocol':identity,'input_manifest':file_pin(input_path),'numeric_profile':file_pin(profile_path),
        'reference_checks':refs,'context_counts':context.context_counts,'actor_calls':0,'new_worlds':0,
        'profile_summary':numeric,'run_source':file_pin(ROOT/'run.py'),'prepare_source':file_pin(ROOT/'prepare.py')}
    save(ROOT/'PREPARATION_RECEIPT.json',receipt)
    for path in (ROOT/'run.py',ROOT/'prepare.py',profile_path,input_path,protocol_path,ROOT/'PREPARATION_RECEIPT.json'):path.chmod(0o444)
    print(json.dumps(receipt,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
