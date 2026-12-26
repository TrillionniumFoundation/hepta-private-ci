"""Restore already frozen research checkpoints; no RNG, inference or fitting."""
import copy
import gzip
import hashlib
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
REPO = Path('/workspace/scratch/131612d1dcfb/hepta')
OLD = REPO / 'research/wsp_root_policy_edit_20261222_a467'
FILES = {
    'target012.json.gz': ('qp_results_v2_v3/SELECTED_TARGET012.json.gz',
        '979cd9504a2a403534e9262c1bfb0c105a71fa9a801a7203d488a8b6745f4b93'),
    'e6.json.gz': ('confirmation_models/e6.json.gz',
        'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'),
    'adam_old.json.gz': ('confirmation_models/adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25.json.gz',
        '66240c139e38315477cb6e79c68394b6306e6b187a2b2bff2128ac4b4748f9e7'),
    'r3.json.gz': ('confirmation_models/r3.json.gz',
        '90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff'),
}


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest())


def write_once(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == raw, path
    else:
        with path.open('xb') as stream:
            stream.write(raw)


def words(model):
    net = model['network']
    rows = net['w2']
    if isinstance(rows[0], list):
        rows = [v for row in rows for v in row]
    values = rows + net['b2']
    assert len(values) == 196
    return b''.join(struct.pack('<d', x) for x in values)


def main():
    models, receipt = {}, dict(schema='hepta-wsp-target012-recovery-v1',
        pinned_commit='c85ff8b89a7111f5deb37e0c42434ab78dac2026',
        scientific_execution=False, entropy_calls=0, new_worlds=0,
        model_forward_calls=0, optimizer_updates=0, production_adoption=False,
        models={})
    for name, (relative, digest) in FILES.items():
        raw = (OLD / relative).read_bytes()
        pin = identity(raw)
        assert pin['sha256'] == digest, relative
        write_once(HERE / 'inputs' / name, raw)
        models[name] = json.loads(gzip.decompress(raw))
        receipt['models'][name] = dict(source='research/wsp_root_policy_edit_20261222_a467/'+relative,
                                     **pin)
    base, candidate = models['e6.json.gz'], models['target012.json.gz']
    a, b = words(base), words(candidate)
    changed = [i for i in range(196) if a[8*i:8*i+8] != b[8*i:8*i+8]]
    allowed = list(range(144)) + [192, 193, 194]
    assert changed == allowed
    stripped_base, stripped_candidate = copy.deepcopy(base), copy.deepcopy(candidate)
    for model in (stripped_base, stripped_candidate):
        del model['network']['w2']
        del model['network']['b2']
    assert stripped_base == stripped_candidate
    assert a[144*8:192*8] == b[144*8:192*8] and a[195*8:196*8] == b[195*8:196*8]
    original = Path('/workspace/scratch/51771058d29e/hard_cvar_inputs_v290_sourceonly/teacher_inputs/e6.json.gz').read_bytes()
    assert identity(original)['sha256'] == 'e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4'
    assert json.loads(gzip.decompress(original)) == base
    write_once(HERE/'inputs'/'e6_original.json.gz', original)
    write_once(HERE/'inputs'/'parent_head196.f64le', a)
    write_once(HERE/'inputs'/'target012_head196.f64le', b)
    patches = [dict(word=i, before=a[8*i:8*i+8].hex(), after=b[8*i:8*i+8].hex()) for i in changed]
    restored = bytearray(b)
    for patch in patches:
        restored[8*patch['word']:8*patch['word']+8] = bytes.fromhex(patch['before'])
    assert bytes(restored) == a
    receipt.update(changed_words=changed, editable_words=allowed, original_e6=identity(original),
        parent_head=identity(a), candidate_head=identity(b), belief_row_unchanged=True,
        all_other_checkpoint_fields_unchanged=True, inverse_word_restore_verified=True,
        full_model_matches_original_e6_despite_gzip_encoding_difference=True)
    write_once(HERE/'inputs'/'word_patch147.json', (json.dumps(patches, indent=2)+'\n').encode())
    for name in ('QP_PROTOCOL_V3.json', 'QP_CONSTRAINT_FREEZE_PROTOCOL_V2.json',
                 'QP_ROOT_INDEPENDENT_REVIEW_V3.json', 'QP_V2_V3_RESULTS.zh.md',
                 'QP_V2_V3_PUBLICATION_MANIFEST.json', 'HISTORY_RECEIPT.json',
                 'qp_results_v2_v3/STATISTICS_RESULT.json',
                 'qp_results_v2_v3/EFFECT_SIZE_DESCRIPTION.json',
                 'qp_results_v2_v3/PARAMETER_PATCH_AND_ROLLBACK.json'):
        raw = (OLD/name).read_bytes()
        write_once(HERE/'reference'/'target012'/name, raw)
    write_once(HERE/'TARGET012_RECOVERY_RECEIPT.json', (json.dumps(receipt, indent=2)+'\n').encode())
    print(json.dumps({k: receipt[k] for k in ('schema', 'changed_words', 'belief_row_unchanged',
          'all_other_checkpoint_fields_unchanged', 'inverse_word_restore_verified', 'new_worlds')}))


if __name__ == '__main__':
    main()
