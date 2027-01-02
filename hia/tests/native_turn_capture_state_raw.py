"""Exercise the actual native state image, including full old/new payloads."""
import ctypes
import hashlib
import json
from pathlib import Path
import random
import struct
import threading
from concurrent.futures import ThreadPoolExecutor

STATE = 65600
INVALID = 0xffffffff
SHORT = 0xfffffffe
MAX_RECORD = 2 * 1024 * 1024
GUARD = b'\xb7' * 31


def frame(op, key=b'', maximum_records=0, maximum_bytes=0, payloads=(), previous=(), slot=0, digest=bytes(32)):
    new = list(payloads) or [b'', b'', b'']
    old = list(previous) or [b'', b'', b'']
    head = struct.pack('<12Q', 1, op, maximum_records, maximum_bytes, len(key),
                       *map(len, new), *map(len, old), slot)
    return head + digest + key[:128].ljust(128, b'\0') + b''.join(new + old)


class Native:
    def __init__(self, path, symbol="f0"):
        self.library = ctypes.CDLL(str(path))
        self.entry = getattr(self.library, symbol)
        self.entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.entry.restype = ctypes.c_uint64
        self.calls = 0
        self.lock = threading.Lock()

    def call(self, source, state, output_len=79):
        original = [bytes(source), b'\xa5' * output_len, bytes(state)]
        regions = [bytearray(GUARD + raw + GUARD) for raw in original]
        arrays = [(ctypes.c_ubyte * len(raw)).from_buffer(raw) for raw in regions]
        pointers = [ctypes.cast(ctypes.byref(raw, len(GUARD)), ctypes.c_void_p) for raw in arrays]
        status = self.entry(pointers[0], len(source), pointers[1], output_len, pointers[2], len(state))
        with self.lock:
            self.calls += 1
        for region in regions:
            assert region[:len(GUARD)] == region[-len(GUARD):] == GUARD
        after = [bytes(region[len(GUARD):-len(GUARD)]) for region in regions]
        assert after[0] == original[0]
        if status in (INVALID, SHORT):
            assert after == original, 'rejection changed a complete buffer'
            return status, None, after[2]
        assert status == 64, status
        assert after[1][64:] == original[1][64:]
        row = struct.unpack('<8Q', after[1][:64])
        assert row[:2] == (1, struct.unpack('<Q', source[8:16])[0])
        return status, row, after[2]


def initialize(native, records=256, capacity=16*1024*1024):
    code, row, state = native.call(frame(0, maximum_records=records, maximum_bytes=capacity), bytes(STATE))
    assert row == (1, 0, 0, 256, 0, 0, 0, 0)
    return state


def budget(native, state, request_bytes):
    source = bytearray(frame(1));struct.pack_into('<Q', source, 40, request_bytes)
    return native.call(source, state)


def commit(native, state, key, payloads, *, previous=(), slot=256, digest=None):
    digest = hashlib.sha256(b'observed:' + b''.join(payloads)).digest() if digest is None else digest
    return native.call(frame(3, key, payloads=payloads, previous=previous, slot=slot, digest=digest), state)


def ordered_state_session(native):
    state = initialize(native, 2, 20)
    new = [b'a', b'bc', b'def']
    code, row, state = budget(native, state, 1)
    assert row == (1, 1, 0, 256, 19, 0, 0, 0)
    code, row, state = commit(native, state, b'request.a', new)
    assert row == (1, 3, 2, 0, 0, 1, 6, 0)
    inserted = state
    code, row, state = native.call(frame(4, b'request.a'), state)
    assert row == (1, 4, 5, 0, 0, 1, 6, 0) and state == inserted
    code, row, state = commit(native, state, b'request.a', new, previous=new, slot=0)
    assert row == (1, 3, 3, 0, 0, 1, 6, 0) and state == inserted
    changed = [b'z', b'bc', b'def']
    same_digest = hashlib.sha256(b'observed:' + b''.join(new)).digest()
    code, row, state = commit(native, state, b'request.a', changed, previous=new, slot=0, digest=same_digest)
    assert row == (1, 3, 8, 0, 0, 1, 6, 0) and state == inserted
    code, row, state = commit(native, state, b'request.a', new, previous=new, slot=0, digest=b'\x01' * 32)
    assert row[2] == 8 and state == inserted
    code, row, state = commit(native, state, b'request.b', [b'1', b'2', b'3'])
    assert row == (1, 3, 2, 1, 0, 2, 9, 0)
    code, row, state = budget(native, state, 1)
    assert row == (1, 1, 1, 256, 0, 2, 9, 1), 'capacity must precede duplicate lookup'
    code, row, state = commit(native, state, b'request.a', new, previous=new, slot=0)
    assert row == (1, 3, 1, 256, 0, 2, 9, 2)
    code, row, state = native.call(frame(5, b'request.a'), state)
    assert row == (1, 5, 6, 0, 0, 1, 3, 2)
    assert state[64:320] == bytes(256)
    code, row, state = native.call(frame(5, b'request.a'), state)
    assert row == (1, 5, 4, 256, 0, 1, 3, 2)
    code, row, state = commit(native, state, b'request.c', new)
    assert row == (1, 3, 2, 0, 0, 2, 9, 2)
    for key in [b'', b'never', b'z' * 129, '未知请求'.encode()]:
        before = state;code, row, state = native.call(frame(4, key), state)
        assert row[2:4] == (4, 256) and state == before
    return state


def rejection_atomicity(native):
    for records, capacity in [(0,1),(257,1),(1,0),(1,16*1024*1024+1),(2**64-1,1)]:
        assert native.call(frame(0, maximum_records=records, maximum_bytes=capacity), bytes(STATE))[0] == INVALID
    state = initialize(native)
    assert native.call(frame(6), state, 63)[0] == SHORT
    assert native.call(frame(6)[:-1], state)[0] == INVALID
    assert native.call(frame(6) + b'x', state)[0] == INVALID
    assert native.call(frame(6), state[:-1])[0] == INVALID
    for offset, value in [(0,2),(8,0),(16,0),(24,1),(32,1),(48,1),(56,1),(64,2),(400,1)]:
        malformed = bytearray(state);struct.pack_into('<Q',malformed,offset,value)
        assert native.call(frame(6), malformed)[0] == INVALID
    for offset, value in [(0,2),(8,7),(16,1),(24,1),(40,1),(96,1)]:
        source = bytearray(frame(6));struct.pack_into('<Q',source,offset,value)
        assert native.call(source, state)[0] == INVALID
    payloads = [b'one', b'two', b'three']
    _,_,state=commit(native,state,b'key',payloads)
    for previous,slot in [([b'one',b'two',b'bad'],1),([b'bad-size',b'two',b'three'],0)]:
        assert commit(native,state,b'key',payloads,previous=previous,slot=slot)[0] == INVALID
    dup = bytearray(state);dup[320:576]=dup[64:320];struct.pack_into('<Q',dup,24,2);struct.pack_into('<Q',dup,32,22)
    assert native.call(frame(6),dup)[0] == INVALID
    maxed=bytearray(state);struct.pack_into('<Q',maxed,40,2**64-1)
    _,row,after=native.call(frame(2),maxed)
    assert row[7]==2**64-1 and after==maxed


def full_extents(native):
    state=initialize(native,256,16*1024*1024)
    parts=[b'R'*(MAX_RECORD-2),b'T',b'O']
    _,row,state=budget(native,state,len(parts[0]));assert row[4]==2
    _,row,state=commit(native,state,b'large',parts);assert row[2]==2 and row[6]==MAX_RECORD
    # This is a 4,194,560-byte actual borrowed source, not a raised generic cap.
    _,row,same=commit(native,state,b'large',parts,previous=parts,slot=0);assert row[2]==3 and same==state
    _,row,state=budget(native,state,MAX_RECORD+1);assert row[2]==1
    for i in range(1,8):
        _,row,state=commit(native,state,('large'+str(i)).encode(),parts);assert row[2]==2
    assert row[6]==16*1024*1024
    _,row,state=budget(native,state,1);assert row[2]==1
    _,row,state=native.call(frame(5,b'large'),state);assert row[6]==14*1024*1024


def randomized_sessions(native, seed):
    rng=random.Random(seed);state=initialize(native,8,1024);rows={};refusals=0
    for step in range(250):
        key=('id'+str(rng.randrange(12))).encode();kind=rng.randrange(5);used=sum(sum(map(len,r['payloads'])) for r in rows.values())
        if kind in (0,1):
            op=4 if kind==0 else 5;before=state;_,reply,state=native.call(frame(op,key),state);record=rows.get(key)
            if record is None:assert reply[2:4]==(4,256) and state==before
            else:
                assert reply[2:4]==((5 if op==4 else 6),record['slot'])
                if op==5:rows.pop(key)
                else:assert state==before
        elif kind==2:
            _,reply,state=native.call(frame(2),state);refusals+=1;assert reply[2]==1
        else:
            old=rows.get(key);parts=[rng.randbytes(rng.randrange(1,30)) for _ in range(3)]
            if old and kind==3:parts=old['payloads']
            _,reply,state=budget(native,state,len(parts[0]))
            if len(rows)>=8 or len(parts[0])>min(1024-used,MAX_RECORD):
                refusals+=1;assert reply[2]==1
            elif sum(map(len,parts))>min(1024-used,MAX_RECORD):
                _,reply,state=native.call(frame(2),state);refusals+=1
            else:
                before=state;_,reply,state=commit(native,state,key,parts,previous=old['payloads'] if old else (),slot=old['slot'] if old else 256)
                if old:assert reply[2]==(3 if old['payloads']==parts else 8) and state==before
                else:
                    assert reply[2]==2
                    expected=next(i for i in range(256) if i not in {r['slot'] for r in rows.values()});assert reply[3]==expected
                    rows[key]={'slot':expected,'payloads':parts}
        _,reply,unchanged=native.call(frame(6),state)
        assert unchanged==state and reply[5:]==(len(rows),sum(sum(map(len,r['payloads'])) for r in rows.values()),refusals)
    return {'seed':seed,'steps':250,'rows':len(rows),'refusals':refusals}


def main():
    import argparse,time,traceback
    parser=argparse.ArgumentParser();parser.add_argument('--library',type=Path,required=True);parser.add_argument('--symbol', choices=['f0', 'codex_hia_native_turn_capture_state'], default='f0');parser.add_argument('--report',type=Path,required=True);args=parser.parse_args()
    assert not __import__("sys").flags.optimize
    assert not args.report.exists()
    native=Native(args.library,args.symbol);started=time.time();report={'schema':'codex.hia.native-turn-capture-state-raw.v1','library_sha256':hashlib.sha256(args.library.read_bytes()).hexdigest(),'source_owner_reference':'477e98d5633eaacbfb2f8a0f2ed76bfdd69e78f0:codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs','symbol':args.symbol,'original_rust_executed':False,'whole_owner_qualified':False,'checks':[]}
    try:
        for name,test in [('ordered-state-session',ordered_state_session),('rejection-atomicity',rejection_atomicity),('full-extent-records',full_extents)]:
            test(native);report['checks'].append({'name':name,'passed':True})
        with ThreadPoolExecutor(max_workers=8) as pool:
            report['sessions']=list(pool.map(lambda seed:randomized_sessions(native,seed),range(32)))
        report['checks'].append({'name':'32-independent-concurrent-sessions-8000-transitions','passed':True});report['passed']=True
    except BaseException as exc:report.update(passed=False,error=str(exc),traceback=traceback.format_exc())
    report.update(native_calls=native.calls,elapsed_seconds=time.time()-started,skipped=0,retries=0);report['inputs_unchanged']=hashlib.sha256(args.library.read_bytes()).hexdigest()==report['library_sha256'];report['passed']=report['passed'] and report['inputs_unchanged'];args.report.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report));raise SystemExit(0 if report.get('passed') else 1)


if __name__=='__main__':main()
