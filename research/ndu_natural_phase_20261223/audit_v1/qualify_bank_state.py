"""Synthetic bank/state qualification only; no natural file or ML import."""
from contextlib import contextmanager
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
import time
import traceback
from unittest.mock import patch

import audit_bank as bank
import audit_state as state
from audit_bundle import canonical, sha
from qualify_codec_tree import synthetic_media, png, wav, avi


def rejected(function):
    try:
        function()
    except (ValueError,KeyError,OSError):
        return
    raise AssertionError('Malformed synthetic evidence was accepted')


def checkpoint(arm):
    raw, rows, offset = [], [], 0
    for index,(name,shape) in enumerate(state.shapes(arm)):
        part = struct.pack('<f',(index+1)/64)*math.prod(shape)
        rows.append(dict(name=name,shape=list(shape),offset=offset,bytes=len(part),
                         requires_grad=not name.startswith('phase.') or arm == 'phase_trainable'))
        raw.append(part); offset += len(part)
    raw = b''.join(raw)
    meta = dict(schema='natural-phase-complete-f32-checkpoint-v1',arm=arm,layout=rows,
        parameters=len(raw)//4,active_parameters=state.count(state.shapes(arm,active=True)),
        original_initial_fusion=state.FUSION,sha256=sha(raw))
    if arm != 'plain':
        meta['phase'] = dict(steps=4,held_U_0=[[0.0]]*4,center=-0.2,scale=0.1,
            signature_repr='SYNTHETIC_ONLY_NO_ENGINE',internal_dtype='binary64',
            parameter_dtype='F32LE',train_body=arm == 'phase_trainable')
    return raw,meta


def gradient(arm, training=False):
    parts, blocks, offset = [], [], 0
    for index,(name,shape) in enumerate(state.shapes(arm,active=True)):
        part = struct.pack('<f',(index+1)/128)*math.prod(shape)
        blocks.append(dict(name=name,shape=list(shape),offset=offset,bytes=len(part),sha256=sha(part)))
        parts.append(part); offset += len(part)
    raw = b''.join(parts)
    scalar = lambda x:struct.pack('>d',x).hex()
    meta = dict(schema='natural-phase-active-gradient-v1',blocks=blocks,
        active_coordinates=len(raw)//4,
        frozen_blocks_not_requested=[n for n,_ in state.BODY] if arm == 'phase_fixed' else [],
        surrogate_value_f64_bits=scalar(-0.25),gradient_l2_f64_bits=scalar(2.0),
        scale_f64_bits=scalar(0.0625),step='1/8',global_norm_cap='1',
        full_active_gradient_arrays_saved=True,actual_serialized_gradient_claimed=False,
        calls=dict(initial=8,head=608,policy=72,advance=64,phase_rows=0 if arm == 'plain' else 8))
    if training:
        meta.update(gradient_seconds=0.125,
            full_gradient=dict(name='gradients/round_01.f32le',bytes=len(raw),sha256=sha(raw)))
    return raw,meta


def altered_checkpoint(raw,meta,offset,word):
    body = raw[:offset]+struct.pack('<f',word)+raw[offset+4:]
    result = deepcopy(meta); result['sha256'] = sha(body)
    return body,result


def altered_gradient(raw,meta,word):
    body = struct.pack('<f',word)+raw[4:]
    result = deepcopy(meta)
    size = result['blocks'][0]['bytes']
    result['blocks'][0]['sha256'] = sha(body[:size])
    return body,result


def fixture(root, defect=None):
    """Invented media/IDs only; this test locally replaces three fixed hashes."""
    targets, values = synthetic_media()
    targets[0] = 'éa b'.encode('utf-8')
    changed = [list(v) for v in values]
    for y in range(8,24):
        for x in range(8,24):
            changed[1][96*y+3*x:96*y+3*x+3] = [128]*3
    changed[2][4000:12000] = [0]*8000
    changed[3][3072:9216] = [128]*6144
    if defect == 'corruption':
        changed[1][0] = (changed[1][0]+1) % 256
    inputs = ['é_ _'.encode('utf-8'),png(changed[1]),wav(changed[2]),avi(changed[3])]
    files, packets = {}, []
    extensions = ('txt','png','wav','avi')
    def add(name,raw):
        files[name] = raw
        return dict(name=name,bytes=len(raw),sha256=sha(raw))
    for index,split in enumerate(bank.EXPECTED_SPLITS):
        video = 'P%02d_%03d' % (40+index,100+index)
        tg = [add('ctx_%02d/target_%d.%s' % (index,m,extensions[m]),raw) for m,raw in enumerate(targets)]
        ip = [add('ctx_%02d/input_%d.%s' % (index,m,extensions[m]),raw) for m,raw in enumerate(inputs)]
        vectors = []
        for mode in range(4):
            words = [0.0]*768
            words[(index+mode*73)%768] = float('nan') if defect == 'nonfinite' else 1.0
            vectors.append(struct.pack('<768f',*words))
        em = add('ctx_%02d/embedding.f32le' % index,b''.join(vectors))
        encoder = [dict(modality=bank.MODES[m],input_sha256=ip[m]['sha256'],
                        unit_f32_sha256=sha(vectors[m])) for m in range(4)]
        if defect == 'linkage':
            encoder[0]['input_sha256'] = '0'*64
        packets.append(dict(video_id=video,split=split,participant_id=video.split('_')[0],
                            mask=[1]*4,targets=tg,inputs=ip,embedding=em,encoder_rows=encoder))
    manifest = canonical(dict(schema='epic16-neural-media-bank-v1',actual_forward_count=64,
        first12_synthetic_rows_used=0,model_parameters_changed=False,packets=packets))
    if len(manifest) > 61803:
        raise AssertionError('Synthetic manifest budget')
    files['BANK_MANIFEST.json'] = manifest.ljust(61803,b' ')
    remaining = bank.TOTAL_BYTES-51949-sum(map(len,files.values()))
    quotient,remainder = divmod(remaining,149)
    if quotient < 0 or quotient+1 > bank.FILE_CAP:
        raise AssertionError('Synthetic filler budget')
    for i in range(149):
        files['unused/fixture_%03d.bin' % i] = bytes([i%256])*(quotient+(i<remainder))
    descriptors = [dict(name=n,bytes=len(b),sha256=sha(b)) for n,b in sorted(files.items())]
    result = canonical(dict(complete=True,exit_code=0,completed_files=descriptors,
                            completed_file_bytes=sum(map(len,files.values()))))
    if len(result) > 51949 or len(files) != 294:
        raise AssertionError('Synthetic complete-result budget')
    files['result.json'] = result.ljust(51949,b' ')
    full = {n:dict(name=n,bytes=len(b),sha256=sha(b)) for n,b in sorted(files.items())}
    for name,raw in files.items():
        path = root/name; path.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
        fd = os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as stream:
            stream.write(raw)
    return dict(BANK_SHA=sha(files['BANK_MANIFEST.json']),RESULT_SHA=sha(files['result.json']),
                IDENTITY_SHA=sha(canonical(full)))


@contextmanager
def synthetic_bank(defect=None):
    with tempfile.TemporaryDirectory(prefix='natural-reader-synthetic-') as name:
        root = Path(name)
        pins = fixture(root,defect)
        with patch.multiple(bank,**pins):
            yield root

def checks(records):
    def passed(name):
        records.append(dict(case=name,passed=True))
    originals = {arm:checkpoint(arm) for arm in state.ARMS}
    for arm,pair in originals.items():
        result = state.verify_checkpoint(*pair,arm)
        if result['parameters'] != (827123 if arm == 'plain' else 827147):
            raise AssertionError('Coordinate count')
        passed('full_f32_checkpoint_'+arm)
        for training in (False,True):
            state.verify_gradient(*gradient(arm,training),arm)
            passed('full_active_gradient_'+arm+('_train' if training else '_pilot'))
    state.compare_initial_checkpoints(originals); passed('three_arm_initial_actual_word_comparison')
    raw,meta = originals['phase_trainable']
    for tag,offset,value in (('nonfinite',0,float('nan')),('base_box',0,4.5),
                            ('phase_box',4*827123+16,1.5)):
        rejected(lambda:state.verify_checkpoint(*altered_checkpoint(raw,meta,offset,value),'phase_trainable'))
        passed('checkpoint_reject_'+tag)
    for tag,mutate in (
        ('activity',lambda m:m['layout'][-1].update(requires_grad=False)),
        ('layout_offset',lambda m:m['layout'][0].update(offset=True)),
        ('missing_block',lambda m:m['layout'].pop()),
        ('shape',lambda m:m['layout'][0].update(shape=[4,768,4])),
        ('phase_contract',lambda m:m['phase'].update(steps=5))):
        copy = deepcopy(meta); mutate(copy)
        rejected(lambda:state.verify_checkpoint(raw,copy,'phase_trainable'))
        passed('checkpoint_reject_'+tag)
    rejected(lambda:state.verify_checkpoint(raw+b'\0\0\0\0',meta,'phase_trainable'))
    passed('checkpoint_reject_trailing_words')
    graw,gmeta = gradient('phase_trainable')
    rejected(lambda:state.verify_gradient(*altered_gradient(graw,gmeta,float('inf')),'phase_trainable'))
    passed('gradient_reject_nonfinite_even_with_updated_block_sha')
    for tag,mutate in (
        ('sha',lambda m:m['blocks'][0].update(sha256='0'*64)),
        ('frozen_list',lambda m:m.update(frozen_blocks_not_requested=['phase.U_1'])),
        ('call_count',lambda m:m['calls'].update(head=607)),
        ('scale',lambda m:m.update(scale_f64_bits=struct.pack('>d',0.25).hex())),
        ('scalar_nonfinite',lambda m:m.update(gradient_l2_f64_bits=struct.pack('>d',float('inf')).hex()))):
        copy = deepcopy(gmeta); mutate(copy)
        rejected(lambda:state.verify_gradient(graw,copy,'phase_trainable'))
        passed('gradient_reject_'+tag)
    with synthetic_bank() as root:
        instance = bank.BankAudit(root)
        if instance.accesses or instance.loaded:
            raise AssertionError('Premature semantic access')
        passed('full_295_identity_before_semantics')
        with patch.object(instance,'_raw',side_effect=AssertionError('Target opened before split guard')):
            rejected(lambda:instance.load('eval'))
        passed('pilot_eval_rejected_before_any_semantic_open')
        packets = instance.load('train')
        if [p['index'] for p in packets] != list(range(8,16)) or any(
                p['mask_f32'] != struct.pack('<4f',1,1,1,1) for p in packets):
            raise AssertionError('Selected context or mask words')
        passed('eight_train_typed_media_corruptions_and_f32_vectors')
        record = dict(records=deepcopy(instance.accesses),identities=deepcopy(instance.identities))
        instance.verify_accesses(record,'pilot')
        instance.postcheck()
        passed('pilot_exact_72_accesses_and_full_postcheck')
        record['records'][0],record['records'][1] = record['records'][1],record['records'][0]
        rejected(lambda:instance.verify_accesses(record,'pilot'))
        passed('reordered_producer_accesses_rejected')
        full = bank.BankAudit(root,mode='train')
        full.load('train'); full.load('eval')
        full.verify_accesses(dict(records=full.accesses,identities=full.identities),'train')
        full.postcheck(); passed('train_exact_144_accesses_and_postcheck')
        path = root/'unused/fixture_000.bin'; previous = path.read_bytes()
        path.write_bytes(bytes([previous[0]^1])+previous[1:])
        rejected(instance.postcheck)
        path.write_bytes(previous)
        passed('changed_unused_original_rejected_by_full_postcheck')
        extra = root/'extra.bin'; extra.write_bytes(b'X'); extra.chmod(0o600)
        rejected(lambda:bank.BankAudit(root))
        extra.unlink(); passed('extra_original_rejected_before_semantics')
        def failed_walk(*args,**kwargs):
            kwargs['onerror'](OSError('synthetic scandir failure'))
        with patch.object(bank.os,'walk',side_effect=failed_walk):
            rejected(instance.postcheck)
        passed('directory_enumeration_error_propagated')
    for defect in ('corruption','nonfinite','linkage'):
        with synthetic_bank(defect) as root:
            instance = bank.BankAudit(root)
            rejected(lambda:instance.load('train'))
            passed('self_consistent_synthetic_binding_reject_'+defect)
    if any(n in sys.modules for n in ('torch','numpy','scipy','mpmath','model_bridge','bank_input','neural_media_model')):
        raise AssertionError('Unexpected scientific/producer import')
    passed('stdlib_only_no_real_bank_or_neural_execution')


def main():
    started,records = time.monotonic(),[]
    result = dict(schema='natural-bank-state-synthetic-qualification-v1',passed=False,
        real_bank_reads=0,real_target_or_embedding_reads=0,model_imports_or_execution=False,
        synthetic_pin_override='Only in test fixture context; production reader has no override flag.')
    try:
        checks(records); result['passed'] = True
    except BaseException as error:
        result.update(failure_type=type(error).__name__,failure=str(error),traceback=traceback.format_exc())
    here = Path(__file__).resolve().parent
    result.update(cases=records,case_count=len(records),wall_seconds=time.monotonic()-started,
        source_files={n:dict(bytes=len((here/n).read_bytes()),sha256=sha((here/n).read_bytes()))
            for n in ('audit_bank.py','audit_state.py','audit_bundle.py','audit_codec.py',
                      'audit_tree.py','qualify_codec_tree.py','qualify_bank_state.py')})
    print(json.dumps(result,sort_keys=True,indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
