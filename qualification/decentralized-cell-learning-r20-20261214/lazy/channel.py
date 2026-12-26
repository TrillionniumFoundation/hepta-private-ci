"""Two independent local processes with counted, versioned request and reply frames."""
from collections import Counter
import hashlib
from itertools import product
from functools import partial
import json
import math
from multiprocessing import get_context
import struct
import tempfile

from protocol import (D, NATIVE, PINS, BOOK, SETS, Suite, Path, np, inject, run, arguments,
                      build_all, bits, request, respond, representative, compare)
from lookup import prepare, execute, verify, ranks
from intent import panel, predict, encode

N = 64
HEADER = struct.Struct('<32sI')


def partition(m):
    return tuple(m.index(y) for y in m)


def catalog(proof, method):
    rows = {tuple(map(int,r)) for path in proof['paths'].values() for r in path['partition']}
    rows.add((0,0,0,0))
    assert all(row == partition(row) for row in rows)
    # Each query specifies the response symbol for each of the four raw codes.
    # Encode a partition by consecutive class ranks; the fixed-width method
    # merges all 3- and 4-class queries into the identity.
    alphabet = set()
    for row in rows:
        if method == 'skip':
            mapping = (0,0,0,0) if len(set(row)) == 1 else (0,1,2,3)
        elif method == 'point':
            op = request(row)
            mapping = tuple(respond(op,c) for c in range(4))
            assert len(set(mapping)) == 1 << bits(op)
            assert all(row[c] == row[representative(op,mapping[c])] for c in range(4))
        else:
            mapping = ranks(row)
        alphabet.add(mapping)
    return tuple(sorted(alphabet))


def ticket(state, method):
    _, _, masks, op, _, _ = state
    if method == 'skip':
        return (0,0,0,0) if op == 0 else (0,1,2,3)
    if method == 'point':
        return tuple(respond(op,c) for c in range(4))
    return ranks(masks)


def encode_frame(version, offset, radices, digits):
    rank, size = 0, 1
    for r,d in zip(radices,digits,strict=True):
        if not 0 <= d < r:
            raise ValueError('digit')
        rank += size * d
        size *= r
    return HEADER.pack(version,offset) + rank.to_bytes(((size-1).bit_length()+7)//8, 'little')


def decode_frame(buf, version, offset, radices):
    size = math.prod(radices)
    width = ((size-1).bit_length()+7)//8
    if len(buf) != HEADER.size + width or HEADER.unpack_from(buf) != (version,offset):
        raise ValueError('header or length')
    value = int.from_bytes(buf[HEADER.size:], 'little')
    if value >= size:
        raise ValueError('out-of-range rank')
    result = []
    for r in radices:
        value, d = divmod(value,r)
        result.append(d)
    return result


def malformed(buf, version, offset, radices):
    bad = [buf[:-1], bytes([buf[0]^1])+buf[1:], HEADER.pack(version,offset+1)+buf[HEADER.size:]]
    size = math.prod(radices)
    n = len(buf) - HEADER.size
    if size < 1 << (8*n):
        bad.append(buf[:HEADER.size]+size.to_bytes(n,'little'))
    for b in bad:
        try:
            decode_frame(b,version,offset,radices)
        except ValueError:
            continue
        raise AssertionError('malformed frame accepted')
    return len(bad)


def sender(pipe, texts, version, alphabet):
    weights = np.array(json.loads((NATIVE/'sender.json').read_bytes()),dtype='<i4')
    assert hashlib.sha256(weights.tobytes()).hexdigest() == PINS['sender_sha256']
    # Only requested positions invoke encode() and the frozen linear sender.
    try:
        for offset in range(0,len(texts),N):
            raw = pipe.recv_bytes()
            keys = decode_frame(raw,version,offset,[len(alphabet)]*N)
            classes = [alphabet[i] for i in keys]
            radices = [len(set(row)) for row in classes]
            digits = []
            for i,(row,r) in enumerate(zip(classes,radices,strict=True)):
                if r == 1:
                    digits.append(0)
                    continue
                code = BOOK[predict(encode(texts[offset+i])[None,:],weights)[0]]
                digits.append(row[code])
            pipe.send_bytes(encode_frame(version,offset,radices,digits))
    finally:
        pipe.close()


def experiment(s, fs, proof, texts, tasks, raw_codes, method, mode):
    dec, actfn, query, qh, physical, ph = fs
    assert proof['query_sha256'] == qh
    alphabet = catalog(proof,method)
    meta = json.dumps(['lazy-telecom-v1',PINS['version'],qh,ph,N,method,mode,alphabet],
                      separators=(',',':')).encode()
    version = hashlib.sha256(meta).digest()
    ctx = get_context('spawn')
    host, remote = ctx.Pipe(duplex=True)
    proc = ctx.Process(target=sender,args=(remote,texts,version,alphabet))
    proc.start()
    remote.close()
    counts, wire, classes = Counter(), Counter(), Counter()
    by_task = [0]*40
    h = hashlib.sha256()
    try:
        for offset in range(0,len(texts),N):
            pending = []
            for t in tasks[offset:offset+N]:
                key = s.groups['test'][t]
                idx = SETS[s.goal(key)[0]] if mode == 'joint' else ()
                w = inject(s,key,idx)
                state = prepare(w,actfn,physical)
                pending.append((key,idx,w,state,t))
            rows = [ticket(state,method) for _,_,_,state,_ in pending]
            radices = [len(set(row)) for row in rows]
            keys = [alphabet.index(row) for row in rows]
            reverse = [len(alphabet)]*N
            req = encode_frame(version,offset,reverse,keys)
            host.send_bytes(req)
            if not host.poll(90):
                raise RuntimeError('sender timeout')
            resp = host.recv_bytes()
            digits = decode_frame(resp,version,offset,radices)
            neg = malformed(req,version,offset,reverse) + malformed(resp,version,offset,radices)
            true_classes = [len(set(state[2])) for _,_,_,state,_ in pending]
            classes.update(true_classes)
            wire.update(round_trips=1, reverse_bytes=len(req), forward_bytes=len(resp),
                        reverse_bits=(math.prod(reverse)-1).bit_length(),
                        forward_bits=(math.prod(radices)-1).bit_length(),
                        batch_lower_bits=(math.prod(true_classes)-1).bit_length(),
                        point_lower_bits=sum((k-1).bit_length() for k in true_classes),
                        application_bytes=len(req)+len(resp), rejected=neg,
                        language_calls=sum(r>1 for r in radices))
            # An independent offline full-code run checks each received reply.
            for j, (key,idx,w,state,t) in enumerate(pending):
                raw = int(raw_codes[offset+j])
                assert digits[j] == rows[j][raw]
                chosen = rows[j].index(digits[j])
                seq,n,ok = compare(s,key,idx,raw,dec,actfn,w,state,chosen,partial(execute,dec,actfn))
                h.update(json.dumps([seq,n,ok],separators=(',',':')).encode()+b'\n')
                extra = len(set(seq)-set(run.reference(s,key)))
                clean = int(ok and not extra)
                by_task[t] += clean
                counts.update(success=int(ok), clean=clean, writes=len(seq), extra=extra, device_reads=n)
    finally:
        host.close()
        proc.join(15)
        if proc.is_alive():
            proc.terminate()
            proc.join()
    assert proc.exitcode == 0 and sum(classes.values()) == len(tasks) == 640
    if method == 'skip':
        assert wire['forward_bits'] == 2*wire['language_calls']
    else:
        assert wire['forward_bits'] == wire[method+'_lower_bits']
    gold = PINS['receiver_forward'][mode]
    assert all(counts[k] == gold[k] for k in counts) and by_task == gold['by_task']
    assert wire['language_calls'] == 640-classes[1]
    return dict(metrics=counts, classes=classes, wire=wire, alphabet=alphabet, version=version.hex(),
                action_read_score_sha256=h.hexdigest(), grouped_clean_verified=True)


def codec_check():
    tests = 0
    for radices in product(range(1,5),repeat=3):
        for digits in product(*(range(r) for r in radices)):
            raw = encode_frame(bytes(32),0,radices,digits)
            assert decode_frame(raw,bytes(32),0,radices) == list(digits)
            tests += 1
    return tests


if __name__ == '__main__':
    args = arguments()
    s = Suite(args.tau)
    text,i,_,_ = panel(s)
    texts = [text[j] for j in np.flatnonzero(i>=74)]
    tasks = (i[i>=74]-74).tolist()
    # Audit-only baseline, unavailable to the lazy sender and request selection.
    w = np.array(json.loads((NATIVE/'sender.json').read_bytes()),dtype='<i4')
    raw = np.array(BOOK)[predict(np.stack([encode(t) for t in texts]),w)]
    assert len(texts) == 640 and np.bincount(raw).tolist() == PINS['receiver_forward']['original']['code_counts']
    proof = json.loads((D/'all.json').read_bytes())['proof']
    out = dict(baseline=dict(application_bytes=PINS['application_bytes'],
                             payload_bytes=PINS['payload_bytes'], calls=640),
               codec_checks=codec_check(), rows=len(texts))
    with tempfile.TemporaryDirectory() as tmp:
        fs = build_all(args.hepta,Path(tmp))
        physical, checked, src = verify(args.hepta,Path(tmp),fs)
        assert src == (D/'physical.hia').read_bytes() and checked == json.loads((D/'physical.json').read_bytes())
        fs += (physical,checked['machine_sha256'])
        for mode in ('original','joint'):
            out[mode] = {}
            for method in ('point','batch','skip'):
                rec = experiment(s,fs,proof,texts,tasks,raw,method,mode)
                print(mode,method,rec['wire'],flush=True)
                out[mode][method] = rec
            assert len({v['action_read_score_sha256'] for v in out[mode].values()}) == 1
    (D/'channel.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
