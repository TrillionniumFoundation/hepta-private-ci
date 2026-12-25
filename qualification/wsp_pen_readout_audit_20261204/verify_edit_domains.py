"""Audit immutable HCSNPD01 head patches and exact inverse patches.

This verifies separate files only. It never replaces a live model or grants use.
"""
from pathlib import Path
import hashlib
import json
import struct

ROOT = Path(__file__).parent
PREFIX = 8 + 2174 * 4
SIZE = 10664
BASE_PIN = '2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74'


def apply(data, source_pin, target_pin, patch, reverse=False):
    if len(data) != SIZE or data[:8] != b'HCSNPD01':
        raise ValueError('model geometry')
    if hashlib.sha256(data).hexdigest() != source_pin:
        raise ValueError('source mismatch')
    out = bytearray(data)
    previous = -1
    for word, old, new in patch:
        if word <= previous or not 2174 <= word < 2664:
            raise ValueError('outside head domain or duplicate')
        previous = word
        offset = 8 + 4 * word
        expected, changed = (new, old) if reverse else (old, new)
        if bytes(out[offset:offset+4]).hex() != expected:
            raise ValueError('stale old word')
        replacement = bytes.fromhex(changed)
        if len(replacement) != 4:
            raise ValueError('word geometry')
        value = struct.unpack('<f', replacement)[0]
        if not (-float('inf') < value < float('inf')):
            raise ValueError('nonfinite word')
        out[offset:offset+4] = replacement
    result = bytes(out)
    if result[:PREFIX] != data[:PREFIX]:
        raise ValueError('protected prefix changed')
    if hashlib.sha256(result).hexdigest() != target_pin:
        raise ValueError('target mismatch')
    return result


def main():
    base = (ROOT/'hcsn-pen-phase-v1.bin').read_bytes()
    assert hashlib.sha256(base).hexdigest() == BASE_PIN
    rows = []
    for name in ('ridge_17','mse_lbfgs_17','ce_lbfgs_17'):
        candidate = (ROOT/'candidates'/f'{name}.bin').read_bytes()
        assert candidate[:PREFIX] == base[:PREFIX]
        target_pin = hashlib.sha256(candidate).hexdigest()
        patch = []
        for word in range(2664):
            offset=8+4*word
            old=base[offset:offset+4];new=candidate[offset:offset+4]
            if old!=new:patch.append([word,old.hex(),new.hex()])
        assert len(patch)==490
        assert apply(base,BASE_PIN,target_pin,patch)==candidate
        assert apply(candidate,target_pin,BASE_PIN,patch,reverse=True)==base
        corrupted=bytearray(candidate);corrupted[-1]^=1
        try:
            apply(bytes(corrupted),target_pin,BASE_PIN,patch,reverse=True)
            raise AssertionError('corrupt source accepted')
        except ValueError as e:assert str(e)=='source mismatch'
        illegal=[[0,base[8:12].hex(),base[8:12].hex()]]+patch
        try:
            apply(base,BASE_PIN,target_pin,illegal)
            raise AssertionError('protected domain accepted')
        except ValueError as e:assert 'outside head domain' in str(e)
        row={'name':name,'source_sha256':BASE_PIN,'candidate_sha256':target_pin,
             'model_bytes':SIZE,'protected_prefix_bytes':PREFIX,
             'protected_prefix_sha256':hashlib.sha256(base[:PREFIX]).hexdigest(),
             'changed_word_count':len(patch),'changed_domain':[2174,2664],
             'edit_apply_exact':True,'inverse_restores_exact_bytes':True,
             'corrupt_source_rejected':True,'protected_domain_rejected':True,
             'production_adoption':False,'patch_le_hex':patch}
        rows.append(row)
    (ROOT/'edit_domain_manifest.json').write_text(json.dumps({'format':'hcsnpd01-exact-head-delta-v1','candidates':rows},indent=2)+'\n')
    print(json.dumps([{k:v for k,v in row.items() if k!='patch_le_hex'} for row in rows],indent=2))


if __name__=='__main__':main()
