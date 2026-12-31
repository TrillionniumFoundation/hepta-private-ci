"""Minimum side information for an announced retrospective slowdown by 128.

Only the 11-bit path can preserve every old hidden coordinate. The three-bit
comparison is for the fixed target clock and future classifications only.
"""
import numpy as np
from fractions import Fraction
from bridge import STATE, Engine, check, make_engine, validate, validate_state

FACTOR = 128
FIRST = (1075+FACTOR-1)//FACTOR


class Companion:
    """Maintain an additional packed clock beside the live integer reader from cold start."""
    def __init__(self,kernel,bits,width):
        check(width in (3,11))
        self.width = width
        self._limit = 16 if width==3 else 1075
        self.packed = bytes(8*width)
        self._kernel = kernel
        self.current = Engine(kernel.events,bits)

    def _values(self):
        data = int.from_bytes(self.packed,'little')
        words = STATE.unpack(self.current.state)[3:]
        out = []
        for i,w in enumerate(words):
            t = w>>10
            code = (data>>(self.width*i))&((1<<self.width)-1)
            if t < 1075:
                check(t%FACTOR==0 and code==0)
                out.append(t//FACTOR)
            else:
                check(FIRST+code<=self._limit)
                out.append(FIRST+code)
        return out

    def feed(self,events):
        # Decode the previous hint, process only the new events and forget this scratch vector.
        active = [not bool(w&16) for w in STATE.unpack(self.current.state)[3:]]
        values = self._values()
        for c,g,r,dt in events:
            validate(c,g,r,dt)
            check(dt%FACTOR==0)
            for i,seen in enumerate(active):
                if seen:
                    values[i] = min(self._limit,values[i]+dt//FACTOR)
            if r in (1,2):
                active[2*c+g] = True
        updated = sum(max(0,value-FIRST)<<(self.width*i) for i,value in enumerate(values))
        updated = updated.to_bytes(8*self.width,'little')
        rows = self.current.run(events)
        self.packed = updated
        return rows

    def read_at_new_clock(self,terminal_page):
        # An offline alternative. The main Timeline never silently treats an approximation as exact.
        raw,_ = self._kernel.bridge(terminal_page,self.current,Fraction(1))
        new = make_engine(self._kernel,raw)
        packet = list(STATE.unpack(self.current.state))
        packet[1] = new.identity
        for i,age in enumerate(self._values()):
            packet[i+3] = (packet[i+3]&1023)|(age<<10)
        new.state = STATE.pack(*packet)
        validate_state(new)
        return new


def compare(kernel,bits,owner,limits):
    c = limits.index(15)
    page = owner.snapshot()
    starts,full,queries = set(),set(),set()
    compact_differences = rows = 0
    for t in range(FIRST,1076):
        # Keep the same count, elapsed sum, maximum, gcd and old live state.
        span = 1075*FACTOR
        x = [(c,0,0,span),(c,0,0,span-t*FACTOR),(c,0,2,0),(c,0,3,0),
             (c,0,0,(t-1)*FACTOR),(c,0,0,FACTOR)]
        small = Companion(kernel,bits,3)
        exact = Companion(kernel,bits,11)
        for m in (small,exact):
            m.feed(x[:5])
            m.feed(x[5:])
        assert small.current.state == exact.current.state
        starts.add(small.current.state)
        a,b = small.read_at_new_clock(page),exact.read_at_new_clock(page)
        reference = make_engine(kernel,np.unpackbits(np.frombuffer(a.model[32:],'u1'),
                                                     bitorder='little').tobytes())
        reference.run([(v,g,r,dt//FACTOR) for v,g,r,dt in x])
        assert b.state==reference.state
        full.add(b.state)
        compact_differences += int(a.state!=reference.state)
        future = [(c,0,0,0)]+[(c,0,0,1)]*7
        y = reference.run(future)
        assert np.array_equal(a.run(future),y)
        assert np.array_equal(b.run(future),y)
        queries.add(y.tobytes())
        rows += len(y)

    # One simultaneous 64-ticket stream including cancellation, conflict and duplicates.
    rng = np.random.default_rng(920005)
    stream = [(int(c),int(g),int(r),int(t)*128) for c,g,r,t in
              rng.integers(0,[32,2,5,3],(512,4))]
    two = [Companion(kernel,bits,k) for k in (3,11)]
    for i in range(0,len(stream),13):
        for m in two:
            m.feed(stream[i:i+13])
    small,exact = [m.read_at_new_clock(page) for m in two]
    reference.reset()
    reference.run([(c,g,r,dt//FACTOR) for c,g,r,dt in stream])
    assert reference.state==exact.state
    future = rng.integers(0,[32,2,5,3],(512,4)).tolist()
    y = reference.run(future)
    assert np.array_equal(small.run(future),y) and np.array_equal(exact.run(future),y)
    assert len(starts)==1 and len(queries)==8 and len(full)==1067 and compact_differences==1059
    return dict(old_states=len(starts),different_output_futures=len(queries),exact_states=len(full),
                compact_bytes=len(two[0].packed),exact_bytes=len(two[1].packed),
                compact_hidden_errors=compact_differences,exact_hidden_errors=0,
                classification_rows=rows+len(future),classification_errors=0,
                additional_stream_prefix=len(stream))
