"""Replay real temporal weights against the old scalar HIA, its finite quotient and controls."""
import ctypes as ct
import json
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from batch import Kernel, Engine, TableEngine, STATE, EVENT, HEADER, MAX, PARENT, outputs, packet, sha

if not __debug__:
    raise RuntimeError('tests require assertions')
for name,digest in {
    'model.py':'d63c187fa42bcc141455ae4c2a52d103a95f8d49098d7001427823a551f333a1',
    'verify.py':'97f2c1cc6c0481739988509029d8fae9d07a4a96c6029faabf1713d91eb6cf77',
    'controls.py':'7766e4ba25c66f07292d35b572993f409086950b094ad42e73bb16c41e877eab'
}.items():
    assert sha((D.parent/'joint_temporal'/name).read_bytes()) == digest
from model import Reader, edit_duration
from controls import Attention, Table, decode, local, oracle, prefer, horizon
from verify import cases, inputs, example, quotient


def load(work,tmp):
    os.environ['TMPDIR'] = tempfile.tempdir = str(tmp)
    bits,_,floating,identity = inputs(work,tmp/'affine')
    assert sha(bits.tobytes()) == PARENT
    return (Engine(Kernel(work/'deps',tmp),bits),
            TableEngine(Kernel(work/'deps',tmp,lookup=True)),bits,floating,identity)


def unpack(state):
    fields = STATE.unpack(state)
    slots = np.array(fields[3:],dtype='<u8')
    a = ((slots[:,None]>>np.arange(6,dtype='<u8'))&1).astype('<f8')
    b = np.zeros_like(a)
    b[:,:4] = (slots[:,None]>>np.arange(6,10,dtype='<u8'))&1
    b[:,4] = np.where(a[:,4]==1,0.,np.ldexp(1.,-(slots>>10).astype('i4')))
    return fields[2],b,a


def replay(e,t,bits,floating):
    old = Reader(bits,floating)
    direct = Table()
    rng = np.random.default_rng(271271)
    networks = {'first':Attention(),'broad':Attention('broad'),'float32':Attention(dtype='f4')}
    mismatches = {name:[] for name in networks}
    tokens = episodes = chunks = 0
    for group,events in cases():
        episodes += 1
        tokens += len(events)
        e.reset()
        t.reset()
        old.reset()
        direct.reset()
        before = e.kernel.calls
        out = e.run(events)
        labels = t.run(events)
        assert e.kernel.calls == before+1
        assert labels[:,0].tolist() == out[:,0].tolist() == oracle(events)
        for name,net in networks.items():
            stream = net.stream(events)
            assert stream == net.run(events)
            for j,(guess,true) in enumerate(zip(stream,out[:,0],strict=True)):
                if guess != true:
                    mismatches[name].append([group,j,guess,int(true)])
        tail,short = e.state,t.state
        e.reset()
        t.reset()
        for j,ev in enumerate(events,1):
            step = e.run([ev],first=j)[0]
            other = t.run([ev],first=j)[0]
            assert np.array_equal(step,out[j-1]) and np.array_equal(other,labels[j-1])
            assert old.step(*ev)==direct.step(*ev)==step[0]
            assert np.array_equal(step[1:],old.scores)
            seq,b,a = unpack(e.state)
            assert seq==j and a.tobytes()==old.a.tobytes() and b.tobytes()==old.b.tobytes()
            assert STATE.unpack(t.state)[3:]==tuple(direct.state)
        assert e.state == tail and t.state == short
        e.reset()
        t.reset()
        i = 0
        while i < len(events):
            n = min(int(rng.integers(1,18)),len(events)-i)
            assert np.array_equal(e.run(events[i:i+n],first=i+1),out[i:i+n])
            assert np.array_equal(t.run(events[i:i+n],first=i+1),labels[i:i+n])
            chunks += 1
            i += n
        assert e.state == tail and t.state == short
    assert floating.calls == 768*tokens
    assert {k:len(v) for k,v in mismatches.items()} == dict(first=3,broad=0,float32=4)
    return dict(episodes=episodes,events=tokens,comparison_calls=floating.calls,
                attention_errors=mismatches,
            batch_calls=episodes,split_calls=chunks,state_differences=0,score_differences=0)


def pair_program(c,l,i,j):
    # Realize both states at common clock l without injecting any latent state.
    stamps = []
    for g,s in enumerate((i,j)):
        if s == 1:
            stamps.append((l,g,4))
        elif s == 2:
            stamps.append((l,g,3))
        elif s >= 3:
            band,age = divmod(s-3,l+1)
            stamps.append((l-age,g,1+band%2))
            if band>=2:
                stamps.append((l-age,g,3))
    last = 0
    events = []
    for time,g,role in sorted(stamps):
        events.append((c,g,role,time-last))
        last = time
    return events+[(c,0,0,l-last)]


def graph(e,t):
    moves = pairs = event_count = 0
    for l in range(16):
        c = next(k for k in range(32) if horizon(k)==l)
        states = range(4*l+7)
        for s in states:
            prefix = [(c,0,r,d) for r,d in example(l,s)]
            e.reset()
            t.reset()
            if prefix:
                e.run(prefix)
                t.run(prefix)
            ep,tp = e.state,t.state
            for dt in (*range(17),31,1074,1075,1000000):
                for role in range(5):
                    # Independent forks of the same trusted prefix for exhaustive testing.
                    e.state,t.state = ep,tp
                    seq = [(c,0,role,dt)]
                    y,z = e.run(seq),t.run(seq)
                    expected = local(l,s,role,dt)
                    _,b,a = unpack(e.state)
                    assert quotient(l,b[2*c],a[2*c])==expected==STATE.unpack(t.state)[3+2*c]
                    assert y[0,0] == z[0,0] == decode(l,expected)
                    moves += 1
            for u in states:
                e.reset()
                t.reset()
                seq = pair_program(c,l,s,u)
                y,z = e.run(seq),t.run(seq)
                assert np.array_equal(y[:,0],z[:,0])
                assert y[-1,0] == prefer(decode(l,s),decode(l,u))
                assert STATE.unpack(t.state)[3+2*c:5+2*c]==(s,u)
                event_count += len(seq)
                pairs += 1
    return dict(transitions=moves,pairs=pairs,pair_events=event_count)


def extremes(e,t):
    # Long elapsed times, subnormal tail, repeated writes and split at exact batch limit.
    rng = np.random.default_rng(77545)
    seq = [(0,0,2,0),(0,0,3,1074),(0,0,0,1),(0,0,1,0)]
    seq.extend(rng.integers(0,[32,2,5,1000001],(2*MAX-4,4)).tolist())
    pure = Table()
    expected = [pure.step(*ev) for ev in seq]
    e.reset()
    t.reset()
    e.run(seq[:2])
    assert unpack(e.state)[1][0,4] == math.ldexp(1.,-1074)
    e.run(seq[2:3])
    assert unpack(e.state)[1][0,4] == 0.
    e.reset()
    for offset in (0,MAX):
        x = seq[offset:offset+MAX]
        rows = e.run(x,first=offset+1)
        assert rows[:,0].tolist() == expected[offset:offset+MAX] == t.run(x)[:,0].tolist()
    end = e.state
    e.reset()
    for pos in range(0,len(seq),117):
        e.run(seq[pos:pos+117],first=pos+1)
    assert end==e.state
    return dict(events=len(seq),sequence=unpack(end)[0],subnormal_checked=True)


def guards(e,t,bits):
    wire,app = [],[]
    def reject(name,fn,*args,**kw):
        try:
            fn(*args,**kw)
        except ValueError:
            app.append(name)
        else:
            raise AssertionError(name)
    def replace(raw,k,value,width=8):
        return raw[:k]+value.to_bytes(width,'little')+raw[k+width:]
    def invoke(name,engine,command,*,model=None,extra=0):
        size = len(command)-16+extra
        target = ct.create_string_buffer(b'\xff'*size,size)
        code = engine.kernel.invoke(engine.model if model is None else model,command,target)
        assert code == 1 and not any(target.raw),name
        wire.append(name)
    e.reset()
    t.reset()
    original = e.state
    seq = [(1,1,3,0),(1,1,2,1),(1,0,0,1)]
    r = packet(original,seq)
    invoke('short_model',e,r,model=e.model[:-1])
    invoke('wrong_model_magic',e,r,model=replace(e.model,32,0))
    invoke('wrong_state_magic',e,replace(r,0,0))
    invoke('wrong_reader_kind',t,r)
    for off in (8,16,24,32):
        invoke('version_'+str(off),e,replace(r,off,0))
    for name,off,x in [('sequence_gap',560,2),('sequence_zero',560,0),('counter_overflow',40,2**32),
                       ('cold_state',48,0),('bad_age',48,(1076<<10)+16),('false_arm',48,17),
                       ('wrong_count',568,2),('high_count',568,MAX+1),('zero_count',568,0)]:
        invoke(name,e,replace(r,off,x))
    # A bad final event must discard the entire output, including valid earlier events.
    for name,off,x,size in [('context',0,32,1),('ticket',1,2,1),('role',2,5,1),
                            ('reserved',3,1,1),('duration',4,1000001,4)]:
        invoke(name,e,replace(r,len(r)-8+off,x,size))
    invoke('short_output',e,r,extra=-1)
    invoke('long_output',e,r,extra=1)
    reject('empty',e.run,[])
    reject('too_long',e.run,[(0,0,0,0)]*(MAX+1))
    reject('bool_context',e.run,[(True,0,0,0)])
    reject('negative_time',e.run,[(0,0,0,-1)])
    reject('stale_from_host',e.run,seq,first=2)
    assert e.state == original
    e.run(seq)
    committed = e.state
    reject('duplicate_origin',e.run,seq,first=1)
    assert e.state == committed
    # Sequence overflow checks are independent of model byte integrity.
    e.state = replace(original,40,2**32-2)
    e.run([seq[0]],first=2**32-1)
    assert STATE.unpack(e.state)[2] == 2**32-1
    reject('sequence_exhausted',e.run,[seq[0]])
    near = replace(original,40,2**32-2)
    invoke('sequence_crossing',e,packet(near,seq,first=2**32-1))
    e.reset()
    changed = edit_duration(bits,2,0)
    reject('edited_without_new_identity',Engine,e.kernel,changed)
    revised = Engine(e.kernel,changed,expected=sha(changed.tobytes()))
    invoke('state_from_other_version',revised,r)
    trial = [(2,1,1,0),(2,1,3,0),(2,1,0,1)]
    assert e.run(trial)[-1,0] == 0 and revised.run(trial)[-1,0] == 2
    # A self-consistent previous request and state frame is still a valid computation.
    repeat = ct.create_string_buffer(len(r)-16)
    assert e.kernel.invoke(e.model,r,repeat) == 0 and repeat.raw[:STATE.size] == committed
    return dict(wire=wire,api=app,whole_old_packet_accepted=True,edit_changed_final=True)


def run(work):
    with tempfile.TemporaryDirectory(dir=D) as root:
        e,t,bits,float_hia,identity = load(work,Path(root))
        return dict(version=PARENT,integer=e.kernel.identity,lookup=t.kernel.identity,
                    reference=identity,replay=replay(e,t,bits,float_hia),exhaustive=graph(e,t),
                    long_batch=extremes(e,t),guards=guards(e,t,bits),deployed=False,
                    state_bytes=STATE.size,batch_limit=MAX,
                    weight_buffer_bytes=[len(e.model),len(t.model)])


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,indent=1))
