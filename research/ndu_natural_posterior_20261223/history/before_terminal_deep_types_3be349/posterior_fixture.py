"""Synthetic source laws with root groups 3/3/2, never natural inputs or ML."""
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import sys
import types

from posterior_sources import typed,adapter,read

READER=Path(__file__).resolve().parent.parent/'ndu_natural_phase_20261223'/'audit_v1'
READER_MANIFEST_SHA='b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665'
FIXTURE_SHA='dfc6cce19345be9d8041cac270210daeee0910ebdeb3690e1435d90474473d2f'


def admit_helpers():
    raw=read(READER/'NATURAL_AUDIT_SOURCE_MANIFEST.json',65536)
    typed.need(typed.sha(raw)==READER_MANIFEST_SHA,'Frozen eleven-reader source identity')
    manifest=json.loads(raw)
    words={}
    for name,item in manifest['files'].items():
        body=read(READER/name)
        typed.need(item==dict(bytes=len(body),sha256=typed.sha(body)),'Frozen independent reader bytes')
        words[name]=body
    helper=read(READER/'qualify_codec_tree.py')
    typed.need(typed.sha(helper)==FIXTURE_SHA,'Exact previously published standard-library fixture helper')
    words['qualify_codec_tree.py']=helper
    modules={}
    for name in ('audit_codec','audit_tree','qualify_codec_tree'):
        body=words[name+'.py'];path=READER/(name+'.py');digest=typed.sha(body)
        if name in sys.modules:
            module=sys.modules[name]
            typed.need(Path(module.__file__).resolve()==path
                       and getattr(module,'_posterior_fixture_source_sha256',None)==digest,
                       'Fresh or identically admitted standard-library fixture module')
        else:
            module=types.ModuleType(name);module.__file__=str(path);sys.modules[name]=module
            exec(compile(body,str(path),'exec'),module.__dict__)
            module._posterior_fixture_source_sha256=digest
        modules[name]=module
    identities=tuple((name,len(body),typed.sha(body)) for name,body in sorted(words.items()))
    return modules,identities


MODULES,HELPER_IDENTITIES=admit_helpers()
codec,tree,fixture=(MODULES[name] for name in ('audit_codec','audit_tree','qualify_codec_tree'))


def helper_postcheck():
    _modules,identities=admit_helpers()
    typed.need(identities==HELPER_IDENTITIES,'Independent fixture/reader source words unchanged')


def synthetic_laws(alternate_target=False):
    raws,values=fixture.synthetic_media()
    files,base,mask=fixture.fixture(raws,values)
    text=b'NO';decoded=codec.decode(0,text)
    name='objects/0/'+typed.sha(text)+codec.EXTENSIONS[0]
    files[name]=text
    records=[];identities=[];shared={}
    for i in range(8):
        item=deepcopy(base);item['context_index']=i+8
        targets=[(True,value,'ok') for value in values]
        target_text=b'UP' if alternate_target and i==0 else b'NO' if i>=4 else b'OK'
        targets[0]=codec.decode(0,target_text)
        item['target_sha256'][0]=typed.sha(target_text)
        target_words=(target_text,*raws[1:])
        target_binding=[]
        for mode,word in enumerate(target_words):
            target_name='synthetic_targets/%02d/%s'%(i,codec.MODES[mode])+codec.EXTENSIONS[mode]
            files[target_name]=word
            target_binding.append(dict(mode=codec.MODES[mode],name=target_name,bytes=len(word),sha256=typed.sha(word)))
        files['synthetic_targets/%02d/BINDING.json'%i]=typed.canonical(target_binding)
        # The physical output rule is independent of the target: sign+ text
        # emits NO for every context, while all other modality signs collide.
        payload=item['payloads'][13]
        payload.update(bytes=len(text),sha256=typed.sha(text),decoded_valid=True,decode_status='ok',
            feedback_f64_hex=codec.feedback_words(0,decoded).hex(),
            original_file=dict(name=name,bytes=len(text),sha256=typed.sha(text)))
        for payload in item['payloads']:
            mode=codec.MODES.index(payload['mode'])
            output=codec.decode(mode,files[payload['original_file']['name']])
            payload['quality']=codec.pair(codec.quality(mode,output,targets[mode]))
        for leaf in item['leaves']:
            qualities=[F(*map(int,item['payloads'][p]['quality'])) for p in leaf['payload_ids']]
            quality=(sum(qualities)/4+min(qualities))/2
            fee=F(*map(int,leaf['fee']));reward=quality-fee
            leaf.update(quality=codec.pair(quality),reward=codec.pair(reward),reward_q32_raw=round(reward*(1<<32)))
        group=0 if i<3 else 1 if i<6 else 2
        state=struct.pack('<16f',*([group/8]*16));root=(state,mask)
        item['policy_nodes'][0].update(state_f32_hex=state.hex(),public_history_sha256=fixture.digest(root))
        item['initial_public_sha256']=fixture.digest(root)
        for branch in range(8):
            payload=item['payloads'][4+9*branch]
            visible=files[payload['original_file']['name']]
            key=fixture.digest(root+(bytes([branch//2]),visible))
            item['policy_nodes'][branch+1].update(public_history_sha256=key,
                state_f32_hex=struct.pack('<16f',*([0.5+(branch//2)/10]*16)).hex())
            item['first_branches'][branch]['public_key']=key
        # This is actual independent synthetic media/tree verification, not
        # a claimed audit of an archive, checkpoint, interval, or neural head.
        checked=tree.verify_tree(files.__getitem__,item,targets,mask_f32=mask,context_index=i+8,
                                 target_sha256=item['target_sha256'],shared_public=shared)
        typed.need(len(checked['atoms'])==73,'Complete independently checked synthetic tree')
        raw=typed.canonical(item);files['pilot/train_actual/tree_%02d.json'%i]=raw
        records.append(raw);identities.append(dict(bytes=len(raw),sha256=typed.sha(raw)))
    checkpoint=typed.sha(b'SYNTHETIC_CHECKPOINT_NO_NEURAL_MODEL')
    batch=dict(prefix='pilot/train_actual',passed=True,trees=8,atom_count=584,total_count=8192,
               context_indices=list(range(8,16)),tree_json_identities=identities)
    audit=dict(schema='natural-phase-independent-complete-artifact-audit-v1',passed=True,
        source_manifest_sha256=adapter.READER_SHA,actual_model_training_or_reexecution=False,
        original_bytes_modified=False,private_originals_and_audit=True,
        original_archive_sha256=typed.sha(b'SYNTHETIC_ARCHIVE_ATTESTATION_NO_REAL_ZIP'),
        source_binding=dict(entry_sha256=typed.sha(b'SYNTHETIC_GENERATOR_IDENTITY'),
                            scientific_core_files=21,scientific_core_bytes=182756),
        execution_record_binding=dict(passed=True,whole_bank_files=295,whole_bank_identity_sha256=adapter.BANK_IDENTITY),
        schedule=dict(mode='pilot',arm='phase_trainable',batches=[batch],checkpoints=[dict(whole_sha256=checkpoint)]),
        synthetic_only=True,actual_independent_media_tree_checks=8,
        archive_checkpoint_runtime_and_full_audit_attestation_mocked=True,
        CE_interval_or_neural_head_execution=False)
    raw=typed.canonical(audit)
    laws=tuple(adapter.from_audited_tree(raw,typed.sha(raw),body,'pilot/train_actual',i,checkpoint)
               for i,body in enumerate(records))
    helper_postcheck()
    return laws,files,raw
