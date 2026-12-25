"""Prepare allowed/evaluation views; zero model or graph computation."""
from pathlib import Path
import gzip,json,shutil,sys,time
from event_io import Writer,need,pin,read,json_read,jb

OLD=Path('/tmp/wsp0b80-epoch241-rog-v1')
SEMANTIC=Path('/tmp/wsp0b80-semantic177-rog-v1')
ORIGINAL=OLD/'original_source/selected/event/inputs/original_sources'
SOURCE_NAMES=('checked_replay.py','legacy_task.py','joint_task.py','joint_deploy.py','run_head_edit.py','planning.py','run_audit.py')

def main(root):
    cpu,wall=time.process_time(),time.monotonic();root=Path(root).resolve()
    mraw=read(OLD/'INPUT_MANIFEST.json')
    need(pin(mraw)==dict(bytes=1367998,sha256='b597d6f0a36700ecc0bf5d7a34c06eac5af6f807ddcb457bbaec2ea332bc4814'),'fixed241 index')
    original=json.loads(mraw);old_output={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in json_read(OLD/'output/OUTPUT_MANIFEST.json')}
    semantic_output={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in json_read(SEMANTIC/'actual/OUTPUT_MANIFEST.json')}
    allowed,evaluation={},{};cases,evalcases=[],[]
    def save(name,raw,destination):
        path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:f.write(raw)
        destination[name]=pin(raw)
        return name
    for name in SOURCE_NAMES:save('pinned/'+name,read(ORIGINAL/name),allowed)
    save('value_core.py',read(OLD/'fresh64/dependencies/value_core.py'),allowed)
    for p in sorted(root.glob('*.py')):allowed[p.name]=pin(p.read_bytes())
    for a,expected in (('e6','e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4'),('r3','90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff')):
        raw=read(OLD/('fresh64/reproduction/inputs/'+a+'.json.gz'))
        need(pin(raw)['sha256']==expected,'checkpoint identity')
        save('allowed/'+a+'.json.gz',raw,allowed)
    for case in original['cases']:
        name=case['output_name'];base=OLD/'output'/name
        raw=read(base/'ORIGINAL_INPUTS.json.gz',old_output[name+'/ORIGINAL_INPUTS.json.gz'])
        world=json.loads(gzip.decompress(raw));need(world['root']==0 and len(world['states'])==case['states'],'world axes')
        aw={k:world[k] for k in ('public','states','masks','root')}
        common={k:case[k] for k in ('case_id','output_name','ordinal','group','split','states')}
        c=dict(common,world=save('allowed/'+name+'/WORLD.json.gz',gzip.compress(jb(aw),mtime=0),allowed),forward={},actions={})
        e=dict(common,world=save('evaluation_inputs/'+name+'/WORLD.json.gz',raw,evaluation),legacy_reuse={},action_reuse={})
        for a in ('e6','r3'):
            for label,suffix in (('forward','_FORWARD50.f64le.gz'),('actions','_ACTIONS.u8')):
                source=name+'/'+a+suffix;data=read(OLD/'output'/source,old_output[source])
                c[label][a]=save('allowed/'+source,data,allowed)
            e['legacy_reuse'][a]={}
            for l in ('learned','independent'):
                source=name+'/'+a+'_'+l+'_VALUES.json.gz'
                e['legacy_reuse'][a][l]=save('evaluation_inputs/'+source,read(OLD/'output'/source,old_output[source]),evaluation)
        if case['group']=='development177':
            old_prefix=str(case['ordinal']).zfill(3)+'_'+case['case_id']+'/'
            for a,old_a in (('point_A','A_submit_label'),('terminal_B','B_terminal_Q')):
                source=old_prefix+old_a+'_ACTIONS.u8'
                e['action_reuse'][a]=save('evaluation_inputs/'+name+'/'+a+'_OLD_ACTIONS.u8',
                    read(SEMANTIC/'actual'/source,semantic_output[source]),evaluation)
                e['legacy_reuse'][a]={}
                for l in ('learned','independent'):
                    source=old_prefix+old_a+'_'+l+'_VALUES.json.gz'
                    e['legacy_reuse'][a][l]=save('evaluation_inputs/'+name+'/'+a+'_'+l+'_OLD_VALUES.json.gz',
                        read(SEMANTIC/'actual'/source,semantic_output[source]),evaluation)
        cases.append(c);evalcases.append(e)
    need(len(cases)==241 and sum(c['states'] for c in cases)==105400,'fixed all241')
    for name,value in (
        ('CANDIDATE_INPUT_MANIFEST.json',dict(schema='six-arm-allowed-input-v1',inputs=allowed,cases=cases)),
        ('EVALUATION_INPUT_MANIFEST.json',dict(schema='six-arm-evaluation-input-v1',inputs=evaluation,cases=evalcases))):
        with (root/name).open('xb') as f:f.write(jb(value))
    receipt=dict(completed=True,actor_calls=0,graph_calls=0,DP_calls=0,fresh_worlds=0,
        world_count=len(cases),state_count=sum(c['states'] for c in cases),
        original_input_manifest=pin(mraw),
        original_output_manifest=pin(read(OLD/'output/OUTPUT_MANIFEST.json')),
        semantic_output_manifest=pin(read(SEMANTIC/'actual/OUTPUT_MANIFEST.json')),
        candidate_manifest=pin(read(root/'CANDIDATE_INPUT_MANIFEST.json')),
        evaluation_manifest=pin(read(root/'EVALUATION_INPUT_MANIFEST.json')),
        cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,
        scope='data isolation and byte validation only; not candidate construction')
    with (root/'PREPARATION_RECEIPT.json').open('xb') as f:f.write(jb(receipt))
    print(json.dumps(receipt),flush=True)

if __name__=='__main__':main(sys.argv[1])
