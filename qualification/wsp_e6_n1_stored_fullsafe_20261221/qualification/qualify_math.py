"""Independent Fraction expectations for synthetic integer readout and gzip binding."""
import gzip
import json
import struct
from fractions import Fraction as F
import math_cases


def value32(word):
    return F.from_float(struct.unpack('<f', struct.pack('<I', word))[0])


def value64(word):
    return F.from_float(struct.unpack('<d', struct.pack('<Q', word))[0])


def run(output):
    import integer_head
    result = {'finite_words': [], 'scores': [], 'argmax': [], 'rejected': []}
    for bits, words, decode, power, fb, eb in [
        (32, math_cases.F32_WORDS, value32, 149, 23, 8),
        (64, math_cases.F64_WORDS, value64, 1074, 52, 11)]:
        for word in words:
            expected = decode(word)*(1 << power)
            observed = integer_head.grid(word, fb, eb)
            if expected.denominator != 1 or observed != expected.numerator:
                raise ValueError('independent IEEE grid mismatch')
            result['finite_words'].append(dict(bits=bits, word=hex(word), exact_grid=str(observed)))
    for case in math_cases.score_cases():
        h = [integer_head.grid(w,52,11) for w in case['h']]
        q = [integer_head.grid(w,23,8) for w in case['q']]
        observed = integer_head.score3(h,q)
        hf, qf = [value64(w) for w in case['h']], [value32(w) for w in case['q']]
        expected = [sum((hf[j]*qf[49*b+j] for j in range(49)), F(0)) for b in range(3)]
        if [F(x,1<<1223) for x in observed] != expected:
            raise ValueError('independent exact Q forms mismatch')
        encoded = b''.join(x.to_bytes(176,'little',signed=True) for x in observed)
        if [int.from_bytes(encoded[i*176:(i+1)*176],'little',signed=True) for i in range(3)] != observed:
            raise ValueError('full exact score slots')
        if any(abs(x).bit_length() > 1357 for x in observed):
            raise ValueError('proved finite-word capacity')
        result['scores'].append(dict(name=case['name'], exact=[str(x) for x in expected], encoded_hex=encoded.hex()))
    for scores, legal, expected in math_cases.ARGMAX_CASES:
        observed, comparisons = integer_head.first_argmax(scores,legal)
        if observed != expected or comparisons != sum(legal)-1:
            raise ValueError('first legal tie semantics')
        result['argmax'].append(dict(scores=scores, legal=legal, action=observed, comparisons=comparisons))
    bad = [('F32_infinity', lambda: integer_head.grid(0x7f800000,23,8)),
           ('F32_nan', lambda: integer_head.grid(0x7fc00000,23,8)),
           ('F64_infinity', lambda: integer_head.grid(0x7ff0000000000000,52,11)),
           ('bool_word', lambda: integer_head.grid(True,23,8)),
           ('word_overflow', lambda: integer_head.grid(1<<32,23,8)),
           ('empty_mask', lambda: integer_head.first_argmax([0]*6,[0]*6)),
           ('invalid_H_bound', lambda: integer_head.score3([1<<1075]*49,[0]*147)),
           ('incomplete_Q', lambda: integer_head.score3([1<<1074]*49,[0]*146))]
    for name, fn in bad:
        try: fn()
        except ValueError: result['rejected'].append(name)
        else: raise ValueError('invalid synthetic case accepted '+name)
    result['codec'] = codec(output/'codec_fixture')
    result['functional_integer_products'] = result['independent_Fraction_products'] = 4*3*49
    result.update(actual_model_inputs_read=0, model_forward_calls=0, native_calls=0, solver_calls=0,
                  actual_checkpoint_candidates=0, synthetic_codec_checkpoint_files=1)
    return result


def codec(output):
    import numpy as np
    import stored_model
    import durable
    output.mkdir()
    model = dict(schema='SYNTHETIC_CODEC_ONLY_NOT_A_TRAINED_MODEL', keep={'tag':'unchanged'},
        network=dict(w1=[[0.1,-0.0]], b1=[0.2], w2=[[0.0]*48 for _ in range(3)]
                     +[[0.1,-0.0]+[0.125]*46], b2=[0.0,0.0,0.0,-0.0]))
    raw = gzip.compress((json.dumps(model, sort_keys=True)+'\n').encode(), mtime=0)
    theta = np.asarray([row+[bias] for row,bias in zip(model['network']['w2'],model['network']['b2'])], dtype='<f8').reshape(196)
    fixed = theta[147:].tobytes()
    parameters = b'\0'*(441*8)+fixed+b'\0'*(196*8)
    q32 = b''.join(struct.pack('<I', math_cases.F32_WORDS[i%len(math_cases.F32_WORDS)]) for i in range(147))
    count, events = {}, []
    def event(kind, **fields): events.append(dict(kind=kind, **fields))
    def write(name, data):
        durable.write_bytes(output/name, data)
        return dict(name=name, **durable.pin(data))
    def save(name, data): return write(name, (json.dumps(data, sort_keys=True)+'\n').encode())
    write('SYNTHETIC_SOURCE.json.gz', raw)
    encoded, head = stored_model.build(dict(model=model, theta0=theta), raw, q32, parameters,
                                       output, count, write, save, event)
    restored = json.loads(gzip.decompress(encoded))
    if head[147*8:] != fixed or stored_model.non_q(restored) != stored_model.non_q(model):
        raise ValueError('independent unchanged non-Q and original non-F32 B')
    for i, w in enumerate(math_cases.F32_WORDS[j%len(math_cases.F32_WORDS)] for j in range(147)):
        observed = F.from_float(struct.unpack_from('<d', head, i*8)[0])
        if observed != value32(w):
            raise ValueError('independent native-output-word lift')
    save('FUNCTIONAL_EVENTS.json', events)
    return dict(passed=True, source=durable.pin(raw), candidate=durable.pin(encoded),
                original_nonF32_B49_raw_bytes_unchanged=True, all_nonQ_fields_unchanged=True,
                synthetic_F32_lifts_checked=147, counts=count, actual_checkpoint_inputs=0)
