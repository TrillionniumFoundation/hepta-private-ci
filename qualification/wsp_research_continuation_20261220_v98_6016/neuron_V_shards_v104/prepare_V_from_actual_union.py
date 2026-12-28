"""Bind complete real E outputs, then prepare six V sources; no DP/model import."""
from pathlib import Path, PurePosixPath
import ast, json, os, resource, signal, sys

HERE=Path(__file__).resolve().parent
EBASE=Path('/tmp/wsp601614-neuron-shards-v103')
PARENT=Path('/workspace/scratch/601614ff46a5/neuron_runtime_image_contract_v102_owned_r2/source_candidate')
sys.path.insert(0,str(EBASE))
from prep_common import need,pin,encoded,compact,write,cloud
from upstream_binding import read,terminal,bind_one as bind_G
from collected_shard_binding import bind_one as bind_E

REMOTE='/home/qian-qi/.local/hepta-research-wsp601614-fresh64-v104-three-v'
CONTROL={'host':'rog','executable':'/home/qian-qi/.local/bin/hepta-compute',
    'cwd':'/home/qian-qi','cpu_quota_percent':100,'memory_max_bytes':805306368,'nice':15}

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(20,21));resource.setrlimit(resource.RLIMIT_AS,(384<<20,384<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));signal.alarm(40)
    need(len(sys.argv)==5,'SIX_E_DESCRIPTORS E_UNION E_COMPLETION UNION_AUTHORITY_STATUS')
    freeze=json.loads(read(HERE/'SOURCE_FREEZE.json',2<<20))
    for row in freeze['files']:read(HERE/row['name'],4<<20,{k:row[k] for k in ('bytes','sha256')})
    protocol_raw=read(HERE/'PROTOCOL_FROZEN.json',1<<20);protocol=json.loads(protocol_raw)
    original=json.loads(read(PARENT/'PROTOCOL_FROZEN.json',1<<20,protocol['original_protocol']))
    eprotocol=json.loads(read(EBASE/'PROTOCOL_FROZEN.json',1<<20,protocol['E_protocol']))
    descriptor_raw=read(sys.argv[1],128<<10);descriptors=json.loads(descriptor_raw)
    need(set(descriptors)=={str(i) for i in range(6)},'all six actual E descriptors')
    uraw=read(sys.argv[2],4<<20);fraw=read(sys.argv[3],64<<10)
    union,final=json.loads(uraw),json.loads(fraw);authority=terminal(sys.argv[4])
    need(union['schema']=='fresh64-complete-E-shard-union-v1' and union['complete']
         and not union['one_child_claimed'] and union['descriptor']==pin(descriptor_raw)
         and final['completed'] and final['result']==pin(uraw)
         and union['actual_new_Actor_calls']==166194 and union['actual_new_extra_representation_calls']==110796,
         'complete actual original-three-arm E union and final byte closure')
    need(union['partition_canonical_sha256']==protocol['world_partition_canonical_sha256']
         and [r['shard_id'] for r in union['shards']]==list(range(6)), 'same six fixed world sets')
    expected=[(w,l,m) for w in range(64) for l in ('own','independent') for m in ('e6','rn32','adam')]
    need([(r['world'],r['law'],r['model']) for r in union['frames_in_original_order']]==expected,
         'all384 complete logical frames in original order')
    gdesc=json.loads(read(PARENT.parent/'recovered_after_offline_v103/ORIGINAL_E_UPSTREAM_DESCRIPTOR.json',128<<10,
        {'bytes':841,'sha256':'90e81a9a111c0b177f421fbc80aa344a1b339eee8d23172a7ae283b0b771661c'}))['G']
    gcfg,gresult,gbound,gfiles=bind_G('G',gdesc,original)
    need(union['numerical_contract']==gresult['numerical_contract'],'same actual G/E union runtime')
    gcollect=json.loads(read(gdesc['collect_stdout'],2<<20))['result']
    template=json.loads(read(PARENT/'CONFIG_V_SOURCE_TEMPLATE.json',1<<20))
    template.pop('requires_actual_upstream')
    partition=json.loads(read(EBASE/'WORLD_PARTITION_FROZEN.private.json',128<<10))
    own={}
    for name,expected_pin in protocol['own_source_members'].items():
        raw=read(HERE/'source'/name,256<<10,expected_pin);ast.parse(raw)
        own[name]=(raw,len(raw),pin(raw)['sha256'])
    cloud_template=read(HERE/'CLOUD_TEMPLATE.py',16<<10).decode()
    shared_inputs=HERE/'actual_union_inputs';shared_inputs.mkdir(mode=0o700,exist_ok=False)
    write(shared_inputs/'E_UNION.json',uraw);write(shared_inputs/'E_UNION_COMPLETION.json',fraw)
    jobs=[]
    for sid in range(6):
        ecfg,eresult,ebound,efiles=bind_E('E',descriptors[str(sid)],eprotocol,sid)
        need(ebound==union['shards'][sid]['actual_upstream_and_artifacts']
             and eresult['numerical_contract']==union['numerical_contract'],
             'each actual E source/receipts/full artifacts still exactly belongs to union')
        ecollect=json.loads(read(descriptors[str(sid)]['collect_stdout'],2<<20))['result']
        bindings={}
        def add(role,stage,basename,transport_name):
            cfg,files,collect=(gcfg,gfiles,gcollect) if stage=='G' else (ecfg,efiles,ecollect)
            name=cfg['key']+'/'+basename;file=files[name]
            remote=[x for x in collect['outputs']['files'] if x['name']==name]
            need(len(remote)==1 and {k:remote[0][k] for k in ('bytes','sha256')}==file['pin'],
                 'same actual local and original official collected bytes')
            path=PurePosixPath(remote[0]['path'])
            need(str(path).startswith('/home/qian-qi/.local/state/hepta-compute/jobs/')
                 and not any(p in ('.','..') for p in path.parts),'normal original owned collector path')
            bindings[role]={'name':transport_name,**file['pin'],'local_path':file['path'],
                'remote_path':str(path),'source_stage':stage,'source_artifact':name}
        for stage in ('G','E'):
            for suffix,basename in (('result','RESULT.json'),('finalization','FINALIZATION.json')):
                add('prior_'+stage+'_'+suffix,stage,basename,stage+'_'+basename)
        add('G_publics','G','ALL_PUBLICS_BEFORE_GRAPHS.private.json','ALL_PUBLICS_BEFORE_GRAPHS.private.json')
        add('G_graph_index','G','GRAPH_INDEX.json','GRAPH_INDEX.json')
        for i in range(4):add('G_graph_%02d'%i,'G','GRAPH_PART_%02d.bin'%i,'GRAPH_PART_%02d.bin'%i)
        add('E_projection_index','E','PROJECTION_INDEX.json','PROJECTION_INDEX.json')
        for i in range(3):add('E_projection_%02d'%i,'E','PROJECTION_PART_%02d.bin'%i,'PROJECTION_PART_%02d.bin'%i)
        for role,name,raw in (('prior_E_union','E_UNION.json',uraw),('prior_E_union_completion','E_UNION_COMPLETION.json',fraw)):
            bindings[role]={'name':name,**pin(raw),'local_path':str(shared_inputs/name),
                'remote_path':REMOTE+'/shared_inputs/'+name,'source_stage':'after-only-complete-E-union'}
        jobs.append(prepare_one(sid,template,protocol,protocol_raw,partition,bindings,
            gbound,ebound,uraw,fraw,authority,own,cloud_template))
    write(HERE/'ACTUAL_V_PREPARATION.json',{'schema':'six-V-shards-actual-upstream-source-preparation-v1',
        'E_descriptors':pin(descriptor_raw),'E_union':pin(uraw),'E_union_completion':pin(fraw),
        'E_union_authority':authority,'jobs':jobs,'new_Actor_DP_entropy_solver_calls':0,
        'remaining_gate':'root actual source/input review then normal plan; no automatic execution'})
    print(json.dumps({'prepared_V_shards':len(jobs),'new_scientific_calls':0},sort_keys=True))

def prepare_one(sid,template,protocol,protocol_raw,partition,bindings,gbound,ebound,uraw,fraw,authority,own,cloud_template):
    need(len(bindings)==16 and len({r['name'] for r in bindings.values()})==16
         and all(0<=r['bytes']<=4<<20 for r in bindings.values())
         and sum(r['bytes'] for r in bindings.values())<=8<<20,'unchanged exact private input caps')
    for row in bindings.values():read(row['local_path'],4<<20,{k:row[k] for k in ('bytes','sha256')})
    key=protocol['V_shard_keys'][sid];remote=REMOTE+'/V%02d'%sid
    cfg=dict(template,key=key,namespace=protocol['namespace'],stage='V',shard_id=sid,
        protocol_sha256=pin(protocol_raw)['sha256'],own_source_members=protocol['own_source_members'],
        artifact_names=protocol['artifact_names'],world_partition=partition,
        world_partition_canonical_sha256=protocol['world_partition_canonical_sha256'],
        verification_global_caps=protocol['caps']['slice_caps'],
        shard_verification_limits={k:vs[sid] for k,vs in protocol['caps']['slice_caps'].items()},
        inputs={role:{k:r[k] for k in ('name','bytes','sha256')} for role,r in bindings.items()},
        upstream={'G':gbound,'E':ebound},
        E_union_binding={'manifest':pin(uraw),'completion':pin(fraw),'authority_exit_code':0,
            'output_complete':True,'output_durable':True,'actual_authority':authority})
    cfgraw,body=cloud(cfg,own,cloud_template);target=HERE/('V%02d'%sid);target.mkdir(mode=0o700,exist_ok=False)
    write(target/'CONFIG_FROZEN.private.json',cfgraw);write(target/'CLOUD_FROZEN.py',body)
    rows=sorted((r for r in bindings.values() if r['bytes']),key=lambda r:r['name'])
    manifest={'schema':'hepta-private-input-manifest-v1','owning_task':key,'is_private':True,
        'license_name':'owner-private-research','total_bytes':sum(r['bytes'] for r in rows),
        'files':[{k:r[k] for k in ('name','bytes','sha256')}|{'path':r['remote_path']} for r in rows]}
    write(target/'PRIVATE_INPUT_MANIFEST.json',manifest)
    write(target/'INPUT_BINDING.private.json',{'files':bindings,'source_derived_only':True})
    args=['plan','--request-id',key,'--source',remote+'/CLOUD_FROZEN.py','--provider','colab',
        '--account','sunfo','--accelerator','cpu','--timeout','60','--private-input-manifest',
        remote+'/PRIVATE_INPUT_MANIFEST.json','--colab-private-inputs-v1']
    for name in cfg['artifact_names']:args+=['--artifact',key+'/'+name]
    for phase,phase_args,timeout in (('plan',args,300),('execute',['execute','--request-id',key],1500),
        ('collect',['collect','--request-id',key,'--max-bytes',str(32<<20)],1500)):
        write(target/(phase.upper()+'_REQUEST_AWAIT_ROOT_REVIEW.json'),dict(CONTROL,args=phase_args,
            timeout_seconds=timeout,idempotency_key=key+'-normal-'+phase+'-once'))
    return {'shard_id':sid,'source':pin(body),'config':pin(cfgraw),'private_input_manifest':pin(encoded(manifest)),
        'logical_inputs':len(bindings),'positive_inputs':len(rows),'input_bytes':manifest['total_bytes'],
        'declared_artifacts':len(cfg['artifact_names'])+2,'key':key,'remote':remote}

if __name__=='__main__':main()
