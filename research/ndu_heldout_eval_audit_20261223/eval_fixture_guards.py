"""Focused synthetic guards for the NEW interfaces; no natural files or models."""
from copy import deepcopy
from fractions import Fraction as F
import base64
import hashlib
import json
from pathlib import Path
import struct
import zlib

import eval_bank
import eval_binding
import eval_checkpoints
import eval_execution
import eval_inputs
import eval_metrics
import eval_schedule
from audit_bundle import canonical, need, sha
import audit_state
from eval_common import *


def checkpoint_case(writer,reject):
    initial=bytes(3308588);after=bytearray(initial)
    after[OFFSET:OFFSET+4]=struct.pack('<f',0.5);after=bytes(after)
    rows=[];offset=0
    for name,shape in audit_state.BASE+audit_state.BODY:
        count=1
        for value in shape:count*=value
        rows.append(dict(name=name,shape=list(shape),offset=offset,bytes=4*count,requires_grad=True))
        offset+=4*count
    layout={'layout':rows}
    writer.raw('guards/checkpoint/initial.f32le',initial)
    writer.raw('guards/checkpoint/head.f32le',after)
    writer.json('guards/checkpoint/layout.json',layout)
    result=eval_checkpoints.verify_delta(initial,after,layout)
    need(result['flow_feedback_word_count']==512 and result['all_nonhead_parameter_bytes_equal'],'Full synthetic delta premise')
    changed=bytearray(after);changed[0]=1
    reject('span_nonhead_change',lambda:eval_checkpoints.verify_delta(initial,bytes(changed),layout),
           dict(byte_offset=0,new_byte=1))
    flow=next(row for row in rows if row['name']=='base.flow1_w')
    position=flow['offset']+4*21
    x=bytearray(initial);y=bytearray(after)
    x[position+3]=y[position+3]=128
    reject('flow_negative_zero',lambda:eval_checkpoints.verify_delta(bytes(x),bytes(y),layout),
           dict(byte_offset=position+3,new_byte=128,both_checkpoints=True))
    return dict(passed=True,synthetic_full_bytes=True,actual_checkpoint_identity_or_seed_tested=False,delta=result)


def entry_case(admission,fixture_class,writer,reject):
    bundle=fixture_class()
    raw=b'synthetic exact source\n'
    bundle.add('evidence/source/mock.txt',raw)
    sources={'mock.txt':dict(bytes=len(raw),sha256=sha(raw))}
    config={'synthetic':True}
    payload=dict(schema='fixed-pair-eval-private600-source-payload-v1',config=config,
        files={'mock.txt':dict(sources['mock.txt'],text=raw.decode())})
    packed=zlib.compress(canonical(payload))
    template=admission['originals']['frozen/producer/ENTRY_TEMPLATE.py.txt']
    code=template.decode().replace("BLOB=''","BLOB="+repr(base64.b64encode(packed).decode()),1)
    code=code.replace("BLOB_SHA=''","BLOB_SHA="+repr(sha(packed)),1).encode()
    writer.raw('guards/entry/ENTRY.synthetic.py.txt',code)
    writer.json('guards/entry/payload.json',payload)
    result=eval_binding.entry_envelope(code,template,config,sources,bundle)
    need(result['complete_entry_AST_and_embedded_bytes_bound'],'Exact synthetic embedded original')
    reject('entry_extra_statement',lambda:eval_binding.entry_envelope(
        code+b'EXTRA=1\n',template,config,sources,bundle),dict(append_ascii='EXTRA=1\n'))
    wrong=deepcopy(sources);wrong['mock.txt']['sha256']='f'*64
    reject('embedded_source_changed',lambda:eval_binding.entry_envelope(
        code,template,config,wrong,bundle),wrong)
    return dict(passed=True,source_envelope_and_AST_checked=True,
        synthetic_source_files=1,full_actual35_source_admission_not_qualified=True)


def resource_case(writer,reject):
    r=dict(profile=PROFILE,contract_sha256=CONTRACT_SHA,
        actual_rlimits=dict(CPU=[550,560],AS=[17179869184]*2,FSIZE=[4194304]*2,NOFILE=[64]*2,CORE=[0,0]),
        affinity=[0],nice=15,cgroup_enforced=False,aggregate_memory_or_CPU_quota_claimed=False,
        source_sha256='1'*64,observed_free_storage_bytes=1073741824,storage_reservation_claimed=False,
        native_identity=dict(job_id='synthetic',payload_sha256='2'*64,endpoint='synthetic',
                             kernel_id='synthetic',session_id='synthetic'),
        before_input_attestation_verified=True,after_input_attestation_check_pending=True)
    writer.json('guards/resources/input.json',r)
    eval_execution.resources(r,'1'*64)
    changed=deepcopy(r);changed['actual_rlimits']['CPU']=[551,560]
    reject('resource_CPU_over_limit',lambda:eval_execution.resources(changed,'1'*64),changed)
    changed_bool=deepcopy(r);changed_bool['affinity']=[True]
    reject('resource_bool_CPU_index',lambda:eval_execution.resources(changed_bool,'1'*64),changed_bool)
    return dict(passed=True,real_OS_or_provider_observed=False)


def namespace_case(bundle,checked,writer,reject):
    fake=deepcopy(bundle)
    sources={'synthetic_source_%02d.py'%i:dict(bytes=2,sha256=sha(b'{}')) for i in range(35)}
    fake.put_json('evidence/source_identities.json',sources)
    for name in sources:fake.add('evidence/source/'+name,b'{}')
    fixed=['evidence/source/ENTRY.py','evidence/execution_binding.json','evidence/full_bank_hash_admission.json',
        'evidence/checkpoint-reconstruction.original.json','evidence/head8-head0-span.original.f32le',
        'checkpoint_reconstruction.json','environment.json','initialization.json','identity_before.json',
        'identity_checks.json','input_accesses.json','verification.json','ARTIFACT_MANIFEST.json']
    for label in LABELS:
        fixed += ['checkpoints/'+label+s for s in ('.f32le','.layout.json')]
        fixed += ['roundtrips/'+label+s for s in ('.before.json','.after.json')]
    for name in fixed:fake.add(name,b'{}')
    result=eval_schedule.namespace(fake,checked)
    need(result['fixed_files']==130,'Independent whole fixed namespace count')
    writer.json('guards/namespace/original_names.json',sorted(fake.files))
    extra=deepcopy(fake);extra.add('extra.txt',b'extra')
    reject('namespace_extra_file',lambda:eval_schedule.namespace(extra,checked),dict(extra='extra.txt'))
    missing=deepcopy(fake);del missing.files['initialization.json'];del missing.raw['initialization.json']
    reject('namespace_missing_file',lambda:eval_schedule.namespace(missing,checked),dict(missing='initialization.json'))
    return dict(passed=True,namespace_only_metadata_placeholders=True,
        fixed_files=130,serialized_objects=result['serialized_object_files'])

def bank_case(frozen,writer,reject):
    original=eval_bank.old.BankAudit
    targets,values=frozen.synthetic_media()
    damaged=[targets[0][::2]+b'_',None,None,None]
    rgb=list(values[1])
    for y in range(8,24):
        for x in range(8,24):rgb[96*y+3*x:96*y+3*x+3]=[128]*3
    audio=list(values[2]);audio[4000:12000]=[0]*8000
    video=list(values[3]);video[3072:9216]=[128]*6144
    damaged[1:]=[frozen.png(rgb),frozen.wav(audio),frozen.avi(video)]
    word=struct.pack('<768f',1.0,*([0.0]*767));embedding=word*4
    raw={}
    for group,items in (('target',targets),('input',damaged)):
        for mode,body in enumerate(items):raw['synthetic/'+group+'_%d'%mode]=body
    raw['synthetic/embedding']=embedding
    descriptions={n:dict(name=n,bytes=len(b),sha256=sha(b)) for n,b in raw.items()}
    packet=dict(split='eval',targets=[descriptions['synthetic/target_%d'%m] for m in range(4)],
        inputs=[descriptions['synthetic/input_%d'%m] for m in range(4)],
        embedding=descriptions['synthetic/embedding'],
        encoder_rows=[dict(modality=m,input_sha256=sha(damaged[k]),unit_f32_sha256=sha(word))
                      for k,m in enumerate(('text','image','audio','video'))])
    class MockHashAdmission:
        wrong=False
        def __init__(self,root,mode):
            need(mode=='pilot','Only constructor hash-admission reuse')
            self.manifest=dict(packets=[deepcopy(packet) for _ in range(8)]+[dict(split='train') for _ in range(8)])
            if type(self).wrong:
                self.manifest['packets'][0]['split']='train'
                self.manifest['packets'][8]['split']='eval'
            self.expected=descriptions;self.accesses=[];self.identities={}
            self.admission=dict(synthetic_hash_constructor_mock=True)
        def _take(self,row,cap,split,kind):
            need(split=='eval','No train semantic access')
            body=raw[row['name']];need(len(body)<=cap,'Synthetic bank read cap')
            self.accesses.append(dict(split=split,kind=kind,name=row['name']))
            self.identities[row['name']]=dict(row)
            return body
        def postcheck(self):return dict(synthetic_hash_postcheck_mock=True)
    for name,body in raw.items():writer.raw('guards/bank/'+name,body)
    writer.json('guards/bank/packet.json',packet)
    eval_bank.old.BankAudit=MockHashAdmission
    try:
        bank=eval_bank.EvaluationBank('/synthetic/no-files-opened')
        packets=bank.load()
        need([p['index'] for p in packets]==list(range(8)) and len(bank._bank.accesses)==72,
             'Eval0..7 selected, exact72 semantic accesses')
        access=dict(records=bank._bank.accesses,identities=bank._bank.identities)
        result=bank.verify_accesses(access)
        wrong=deepcopy(access);wrong['records'][0]['split']='train'
        reject('eval_access_train_label',lambda:bank.verify_accesses(wrong),wrong)
        MockHashAdmission.wrong=True
        other=eval_bank.EvaluationBank('/synthetic/no-files-opened')
        reject('eval_wrong_indices_before_payload',lambda:other.load(),
               dict(eval_indices=[1,2,3,4,5,6,7,8]))
        need(other._bank.accesses==[],'Rejected before any target/input/vector semantic read')
    finally:eval_bank.old.BankAudit=original
    return dict(passed=True,access=result,full295_constructor_hashing_explicitly_mocked=True,
                no_actual_bank_file_read=True)


def path_case(arena,writer,reject):
    arena=Path(arena);arena.mkdir(mode=0o700)
    bank=arena/'bank';source=arena/'source'
    bank.mkdir(mode=0o700);source.mkdir(mode=0o700)
    existing=arena/'existing';existing.mkdir(mode=0o700)
    link=arena/'link-to-bank';link.symlink_to(bank,target_is_directory=True)
    originals=[arena/'original.txt']
    writer.raw(str(originals[0].relative_to(writer.root)),b'synthetic original')
    allowed=arena/'allowed'
    need(eval_inputs.new_output(str(allowed),bank,originals,source)==allowed and not allowed.exists(),
         'Allowed output is only admitted, never created by the guard')
    reject('output_inside_bank',lambda:eval_inputs.new_output(str(bank/'child'),bank,originals,source),
           dict(candidate=str(bank/'child'),expected_bank_unchanged=True))
    reject('output_symlink_parent',lambda:eval_inputs.new_output(str(link/'child'),bank,originals,source),
           dict(candidate=str(link/'child'),link_target=str(bank)))
    reject('output_already_exists',lambda:eval_inputs.new_output(str(existing),bank,originals,source),
           dict(candidate=str(existing)))
    need(list(bank.iterdir())==[],'All original bank namespace unchanged')
    return dict(passed=True,bank_unchanged=True,actual_symlink_retained=str(link.relative_to(writer.root)),
                allowed_path_not_created=True)

def completion_case(arena,admission,modules,numeric_root,writer,reject):
    import eval_output
    import eval_gate
    import eval_source
    arena=Path(arena);arena.mkdir(mode=0o700)
    paths={};originals={};records={}
    for key,body in dict(archive=b'opaque synthetic byte-only upstream placeholder\n',
        configuration=b'{"synthetic":true}\n',build_receipt=b'{"synthetic":true}\n',
        native_precollect_gate=b'{"synthetic":true}\n').items():
        path=arena/(key+'.original')
        writer.raw(str(path.relative_to(writer.root)),body)
        paths[key]=path;originals[key]=body
        _,records[key]=eval_source.read(path,65536)
    req=dict(schema='fixed-checkpoint-eval-independent-audit-request-v1',
        reader_source_manifest_sha256=admission['manifest_sha256'],
        bank_root=str(arena/'mock-bank-not-opened'),output=str(arena/'audit'),
        **{k:dict(path=str(paths[k]),bytes=len(v),sha256=sha(v)) for k,v in originals.items()})
    request_raw=canonical(req);request_path=arena/'request.original.json'
    writer.raw(str(request_path.relative_to(writer.root)),request_raw)
    paths['request']=request_path;originals['request']=request_raw
    _,records['request']=eval_source.read(request_path,65536)
    bound=dict(output=arena/'audit',paths=paths,originals=originals,records=records)
    output=modules['io'].PrivateOutput(bound['output'],list(paths.values()))
    eval_output.initialize(output,bound,admission)
    output.json('SOURCE_AFTER.json',dict(complete=True,observations=admission['identities']),262144)
    output.json('INPUTS_AFTER.json',dict(complete=True,observations=records),65536)
    output.json('bank/ADMISSION.json',dict(synthetic_mock=True))
    output.json('bank/POSTCHECK.json',dict(synthetic_mock=True))
    checks={}
    for name in sorted(eval_gate.CHECK_NAMES):
        item=output.json('checks/'+name+'.json',dict(synthetic_integrity_obligation_mock=True))
        checks[name]=dict(original=item,passed=True)
    numeric_root=Path(numeric_root)
    for path in sorted((numeric_root/'pairing').rglob('*.json')):
        body,_=eval_source.read(path,4*1024**2)
        output.write(path.relative_to(numeric_root).as_posix(),body,4*1024**2)
    result=dict(schema='fixed-checkpoint-eval-independent-audit-v1',
        source_manifest_sha256=admission['manifest_sha256'],request_sha256=sha(request_raw),
        original_archive_sha256=sha(originals['archive']),mode=MODE,
        last_stage='complete',errors=[],checks=checks,complete_source_postcheck=True,
        complete_input_postcheck=True,full_error_capture_complete=True,exact_rational_probe=F(1,3),
        fixture_scientific_binding_mock=True)
    terminal=eval_output.finish(output,result,True)
    observed=eval_gate.verify(output.root,admission,sha(request_raw),sha(originals['archive']))
    need(observed['passed'] is True and parse((output.root/'RESULT.private.json').read_bytes())[
        'exact_rational_probe']==['1','3'],'Production finalizer preserves nonintegral exact rational')
    writer.json('guards/completion/first_complete_gate.json',observed)
    output.write('UNEXPECTED.private.txt',b'preserve this deliberate extra prefix')
    reject('audit_gate_extra_original',lambda:eval_gate.verify(
        output.root,admission,sha(request_raw),sha(originals['archive'])),dict(extra='UNEXPECTED.private.txt'))
    eval_output.failure_override(output,ValueError('Synthetic late finalization failure; not a scientific failure'))
    reject('audit_gate_failure_override',lambda:eval_gate.verify(
        output.root,admission,sha(request_raw),sha(originals['archive'])),dict(override='FINALIZATION_FAILURE.private.json'))
    return dict(passed=True,actual_finalizer_and_integrity_gate_exercised=True,
        exact_Fraction_probe=['1','3'],complete_gate_before_deliberate_failures=observed,
        all_deliberate_failed_prefixes_retained=True,
        full_scientific_binding_environment_checkpoint_obligations_mocked=True,
        actual_eval_CLI_integration_qualified=False)
