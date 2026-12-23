"""Synthetic media/tree fixtures only; never opens a natural bank or producer."""
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import struct
import sys
import time
import traceback
import zlib

import audit_codec as codec
import audit_tree as tree


def riff(tag, body):
    return tag+len(body).to_bytes(4, 'little')+body+(b'\0' if len(body) % 2 else b'')


def png(rgb):
    def part(tag, raw):
        return len(raw).to_bytes(4, 'big')+tag+raw+zlib.crc32(tag+raw).to_bytes(4, 'big')
    scan = b''.join(b'\0'+bytes(rgb[i:i+96]) for i in range(0, 3072, 96))
    return (b'\x89PNG\r\n\x1a\n'+part(b'IHDR', struct.pack('>IIBBBBB',32,32,8,2,0,0,0))
            +part(b'IDAT', zlib.compress(scan, 0))+part(b'IEND', b''))


def wav(samples):
    body = riff(b'fmt ', struct.pack('<HHIIHH',1,1,16000,32000,2,16))
    body += riff(b'data', struct.pack('<16000h', *samples))
    return riff(b'RIFF', b'WAVE'+body)


def avi(rgb):
    avih = struct.pack('<14I',250000,12288,0,16,4,0,1,3072,32,32,0,0,0,0)
    strh = struct.pack('<4s4sIHHIIIIIIIIhhhh',b'vids',b'DIB ',0,0,0,0,
                       1,4,0,4,3072,0xffffffff,0,0,0,32,32)
    strf = struct.pack('<IiiHHIIiiII',40,32,32,1,24,0,3072,0,0,0,0)
    header = riff(b'LIST', b'hdrl'+riff(b'avih',avih)
                  +riff(b'LIST',b'strl'+riff(b'strh',strh)+riff(b'strf',strf)))
    frames = []
    for f in range(4):
        body = bytearray(3072)
        for y in range(32):
            for x in range(32):
                for c in range(3):
                    body[(31-y)*96+3*x+(2-c)] = rgb[3072*f+96*y+3*x+c]
        frames.append(riff(b'00db',bytes(body)))
    index = b''.join(struct.pack('<4sIII',b'00db',16,4+3080*j,3072) for j in range(4))
    return riff(b'RIFF',b'AVI '+header+riff(b'LIST',b'movi'+b''.join(frames))+riff(b'idx1',index))


def synthetic_media():
    image = tuple((7*y+13*x+31*c) % 256 for y in range(32) for x in range(32) for c in range(3))
    audio = tuple((i*37) % 65536-32768 for i in range(16000))
    video = tuple((43*f+5*y+11*x+29*c) % 256 for f in range(4)
                  for y in range(32) for x in range(32) for c in range(3))
    return [b'OK', png(image), wav(audio), avi(video)], [tuple(b'OK'),image,audio,video]


def digest(pieces):
    blob = b''.join(len(x).to_bytes(8,'big')+x for x in pieces)
    return hashlib.sha256(blob).hexdigest()


def fixture(raws, values):
    """Closed-form perfect-quality law; uniform F32 policy -> (4,3,3,3,3)."""
    files, payloads, nodes, leaves, branches = {}, [], [], [], []
    state = struct.pack('<16f', *([0.0]*16))
    mask = struct.pack('<4f',1,1,1,1)
    rootkey = (state,mask)
    pwords = struct.pack('<5f', *([0.2]*5))
    counts = [4,3,3,3,3]
    def node(key, remaining, hidden):
        nodes.append(dict(public_history_sha256=digest(key), state_f32_hex=hidden.hex(),
            policy_f32_hex=pwords.hex(), normalized_represented_probabilities=[['1','5']]*5,
            integer_counts=counts[:], remaining_refines=remaining))
    def payload(mode):
        raw = raws[mode]
        name = 'objects/%d/' % mode+hashlib.sha256(raw).hexdigest()+codec.EXTENSIONS[mode]
        files[name] = raw
        payloads.append(dict(mode=codec.MODES[mode],bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
            head_f32_sha256='0'*64,decoded_valid=True,decode_status='ok',quality=['1','1'],
            feedback_f64_hex=codec.feedback_words(mode,(True,values[mode],'ok')).hex(),
            original_file=dict(name=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())))
        return len(payloads)-1
    def leaf(ids, count, path, depth):
        charge = F((10,15,19)[depth],64)
        reward = 1-charge
        leaves.append(dict(payload_ids=ids[:],count=count,depth=depth,path=path,
            quality=['1','1'],fee=codec.pair(charge),reward=codec.pair(reward),
            reward_q32_raw=reward.numerator*((1 << 32)//reward.denominator)))
        return len(leaves)-1
    initial = [payload(m) for m in range(4)]
    node(rootkey,2,state)
    leaf(initial,192,['STOP'],0)
    for action in range(4):
        for innovation in (-1,1):
            first = payload(action)
            current = initial[:]
            current[action] = first
            key = rootkey+(bytes([action]),raws[action])
            hidden = struct.pack('<16f',*([action/10]*16))
            node(key,1,hidden)
            stop = leaf(current,6*counts[action],[action,innovation,'STOP'],1)
            refine = []
            for second in range(4):
                group = []
                for sign in (-1,1):
                    terminal = current[:]
                    terminal[second] = payload(second)
                    group.append(leaf(terminal,counts[action]*counts[second],
                                      [action,innovation,second,sign],2))
                refine.append(group)
            branches.append(dict(first_action=action,public_key=digest(key),
                                 stop_leaf=stop,refine_leaves=refine))
    record = dict(schema='natural-phase-complete-actual-tree-v1',original_schema='neural-media-actual-tree-v1',
        initial_public_sha256=digest(rootkey),policy_nodes=nodes,payloads=payloads,leaves=leaves,
        first_branches=branches,payloads_fully_saved=True,integer_total=1024,actual_head_outputs=76,
        actual_byte_decodes=76,policy_calls=9,leaf_scores=73,rng_calls=0,context_index=0,
        target_sha256=[hashlib.sha256(b).hexdigest() for b in raws])
    return files,record,mask


def rejected(function):
    try:
        function()
    except (ValueError, KeyError):
        return
    raise AssertionError('Expected malformed synthetic evidence to be rejected')


def checks(rows):
    def passed(name):
        rows.append(dict(case=name, passed=True))
    raws, values = synthetic_media()
    for mode in range(4):
        decoded = codec.decode(mode, raws[mode])
        assert decoded == (True, values[mode], 'ok')
        assert len(raws[mode]) <= codec.CAPS[mode]
    passed('all_four_media_formats_exact_integer_values_and_video_orientation')
    assert codec.decode(0,b'') == (True,(),'ok')
    assert codec.decode(0,b'\xff')[2] == 'invalid UTF8'
    assert codec.decode(0,b'a'*64)[2] == 'missing EOS within 64 positions'
    assert codec.decode(0,'界'.encode())[1] == tuple('界'.encode())
    passed('text_empty_utf8_invalid_and_eos_boundary')
    bad = bytearray(raws[1]); bad[-1] ^= 1
    rejected(lambda:codec.decode(1,bytes(bad)))
    rejected(lambda:codec.decode(1,raws[1]+b'\0'))
    passed('png_crc_and_trailing_bytes_rejected')
    bad = bytearray(raws[2]); bad[24:28] = (8000).to_bytes(4,'little')
    rejected(lambda:codec.decode(2,bytes(bad)))
    passed('wav_declared_sample_rate_mismatch_rejected')
    bad = bytearray(raws[3]); bad[-56:-52] = (5).to_bytes(4,'little')
    rejected(lambda:codec.decode(3,bytes(bad)))
    passed('avi_index_offset_mismatch_rejected')
    assert codec.quality(0,codec.decode(0,'aé'.encode()),codec.decode(0,b'ae')) == F(1,3)
    assert codec.quality(0,codec.decode(0,b''),codec.decode(0,b'')) == 1
    assert codec.quality(0,codec.decode(0,b'\xff'),codec.decode(0,b'a')) == 0
    passed('text_quality_is_exact_byte_edit_distance_not_unicode_character_distance')
    assert codec.quality(2,(True,(-32768,)*16000,'ok'),(True,(32767,)*16000,'ok')) == 0
    assert codec.quality(1,(True,(0,)*3072,'ok'),(True,(255,)*3072,'ok')) == 0
    passed('numeric_quality_extreme_ranges_exact_zero')
    assert codec.feedback_words(0,(False,(),'invalid UTF8')) == struct.pack('<16d',*([0.0]*15+[-1.0]))
    assert codec.feedback_words(0,(True,(),'ok')) == struct.pack('<16d',*([0.0]*15+[1.0]))
    assert codec.feedback_words(2,(True,(-32768,)*16000,'ok')) == struct.pack('<16d',*([-1.0]*15+[1.0]))
    passed('feedback_invalid_empty_and_audio_extreme_words')
    # Independent host builtin sum comparison; production function uses no builtin float sum.
    assert sys.implementation.name == 'cpython' and sys.version_info >= (3,12)
    for mode, numbers in enumerate(values):
        scale, shift = (32768.0,0.0) if mode == 2 else (127.5,-1.0)
        expected = []
        for bucket in range(15):
            part = numbers[len(numbers)*bucket//15:len(numbers)*(bucket+1)//15]
            expected.append(sum(v/scale+shift for v in part)/len(part) if part else 0.0)
        assert codec.feedback_words(mode,(True,numbers,'ok')) == struct.pack('<16d',*(expected+[1.0]))
    assert codec._compensated_sum([1e16,1.0,-1e16]) == sum([1e16,1.0,-1e16]) == 1.0
    passed('explicit_compensated_feedback_matches_cpython_builtin_on_synthetic_values')
    counts, normalized = tree.integer_policy(struct.pack('<5f',*([0.2]*5)))
    assert counts == [4,3,3,3,3] and normalized == [F(1,5)]*5
    assert tree.integer_policy(struct.pack('<5f',0.8,0.05,0.05,0.05,0.05))[0] == [10,2,2,1,1]
    passed('represented_f32_normalization_largest_remainder_and_tie_order')
    for value in (0.0,-0.1,float('nan'),float('inf')):
        rejected(lambda value=value:tree.integer_policy(struct.pack('<5f',value,.2,.2,.2,.2)))
    passed('nonpositive_and_nonfinite_actor_words_rejected')
    for raw, expected in ((F(1,2),0),(F(3,2),2),(F(5,2),2),
                          (F(-1,2),0),(F(-3,2),-2),(F(-5,2),-2)):
        assert tree.q32(raw/(1 << 32)) == expected
    passed('signed_q32_half_ties_are_nearest_even')
    assert tree.public_digest((b'a',b'bc')) != tree.public_digest((b'ab',b'c'))
    passed('public_history_length_prefix_disambiguation')
    files, record, mask = fixture(raws,values)
    targets = [(True,v,'ok') for v in values]
    def verify(document, available=None, shared=None):
        return tree.verify_tree((files if available is None else available).__getitem__,document,targets,
            mask_f32=mask,context_index=0,target_sha256=record['target_sha256'],shared_public=shared)
    result = verify(record)
    assert len(result['atoms']) == 73 and sum(a['count'] for a in result['atoms']) == 1024
    assert result['rational_metrics'] == dict(G=F(1),fee=F(1069,4096),reward=F(3027,4096),
        depth=F(377,256),text_invalid=F(0),text_empty=F(0),text_bytes=F(2))
    assert result['exact_modal_quality'] == [F(1)]*4
    assert [sum(l['count'] for l in record['leaves'] if l['depth'] == d) for d in range(3)] == [192,156,676]
    passed('full_76_payload_9_node_73_leaf_law_matches_hand_derived_mass_fee_depth')
    mutations = [
        ('leaf_mass',lambda d:d['leaves'][1].update(count=d['leaves'][1]['count']+1)),
        ('leaf_fee',lambda d:d['leaves'][1].update(fee=['0','1'])),
        ('q32_reward',lambda d:d['leaves'][1].update(reward_q32_raw=0)),
        ('payload_pointer',lambda d:d['leaves'][1]['payload_ids'].__setitem__(0,1)),
        ('public_digest',lambda d:d['policy_nodes'][1].update(public_history_sha256='0'*64)),
        ('integer_policy',lambda d:d['policy_nodes'][1].update(integer_counts=[3,4,3,3,3])),
        ('target_identity',lambda d:d['target_sha256'].__setitem__(0,'0'*64)),
        ('remaining_budget',lambda d:d['policy_nodes'][1].update(remaining_refines=2)),
        ('branch_pointer',lambda d:d['first_branches'][0].update(stop_leaf=2)),
        ('bool_is_not_integer_index',lambda d:d['leaves'][0]['payload_ids'].__setitem__(1,True)),
        ('extra_payload_field',lambda d:d['payloads'][0].update(unretained_field=1))]
    for name, mutation in mutations:
        changed = deepcopy(record)
        mutation(changed)
        rejected(lambda:verify(changed))
        passed('tampered_'+name+'_rejected')
    damaged = dict(files); name = record['payloads'][0]['original_file']['name']; damaged[name] = b'NO'
    rejected(lambda:verify(record,damaged))
    passed('actual_media_word_identity_change_rejected')
    shared = {}; verify(record,shared=shared)
    changed = deepcopy(record)
    changed['policy_nodes'][1]['state_f32_hex'] = struct.pack('<16f',*([0.5]*16)).hex()
    rejected(lambda:verify(changed,shared=shared))
    passed('same_public_history_conflicting_state_rejected_across_records')
    assert not any(name in sys.modules for name in ('torch','numpy','scipy','neural_media_tree','neural_media_codecs'))
    passed('no_producer_or_scientific_dependency_imported')


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    destination = Path(args.output)
    if destination.exists():
        raise FileExistsError('Retain every prior synthetic qualification receipt')
    started, rows, error = time.monotonic(), [], None
    try:
        checks(rows)
    except BaseException as caught:
        error = dict(type=type(caught).__name__,message=str(caught),
            frames=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name)
                    for f in traceback.extract_tb(caught.__traceback__)])
    root = Path(__file__).resolve().parent
    sources = {name:dict(bytes=len((root/name).read_bytes()),sha256=hashlib.sha256((root/name).read_bytes()).hexdigest())
               for name in ('audit_codec.py','audit_tree.py','qualify_codec_tree.py')}
    report = dict(schema='natural-phase-independent-codec-tree-synthetic-qualification-v1',
        passed=error is None,checks=len(rows),results=rows,error=error,sources=sources,
        python=platform.python_version(),implementation=sys.implementation.name,
        elapsed_seconds=time.monotonic()-started,natural_bank_read=False,natural_outputs_read=False,
        producer_imported=False,scientific_dependencies_imported=False,
        scope='Synthetic parsing/arithmetic and failure checks only; no neural or natural scientific execution.')
    with destination.open('x') as handle:
        json.dump(report,handle,indent=2,sort_keys=True)
        handle.write('\n')
    print(json.dumps({key:report[key] for key in ('passed','checks','error','elapsed_seconds')},sort_keys=True))
    return 0 if error is None else 1


if __name__ == '__main__':
    raise SystemExit(main())
