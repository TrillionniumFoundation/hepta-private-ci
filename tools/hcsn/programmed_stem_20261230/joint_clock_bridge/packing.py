"""Joint minimum extra bits with an unchanged old HIA snapshot at the 1/128 clock."""
from fractions import Fraction
from pathlib import Path
import json
import math
import os
import sys
import tempfile
import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from bridge import Kernel, Owner, STATE, Engine, make_engine, validate, validate_state, check, sha
from evaluate import ACTUAL, train, durations, horizon

BASE = 9
SCALE = 128


class JointSide:
    """Pack an auxiliary age class per ticket, reusing the old HIA age where exact."""
    def __init__(self,kernel,bits,mode,page=None):
        self.original = Engine(kernel.events,bits)
        self.kernel = kernel
        self.raw = None
        if mode == 'known':
            self.raw,_ = kernel.bridge(page,self.original,Fraction(1))
            caps = [max(BASE,k+1) for k in durations(self.raw)]
        elif mode in ('unknown','exact'):
            check(page is None)
            caps = [16 if mode=='unknown' else 1075]*32
        else:
            raise ValueError('mode')
        self.radix = tuple(k-BASE+1 for k in caps for _ in range(2))
        self.states = math.prod(self.radix)
        self.width = (self.states-1).bit_length()
        self.packed = bytes((self.width+7)//8)

    def ages(self):
        n = int.from_bytes(self.packed,'little')
        check(n < self.states)
        out = []
        for word,r in zip(STATE.unpack(self.original.state)[3:],self.radix,strict=True):
            n,z = divmod(n,r)
            old = word>>10
            if old < 1075:
                check(old%SCALE==0 and not z)
                out.append(old//SCALE)
            else:
                out.append(BASE+z)
        return out

    def feed(self,events):
        events = tuple(tuple(e) for e in events)
        ages = self.ages()
        written = [not bool(x&16) for x in STATE.unpack(self.original.state)[3:]]
        for c,g,r,dt in events:
            validate(c,g,r,dt)
            check(dt%SCALE==0)
            for i,v in enumerate(written):
                if v:
                    ages[i] = min(self.radix[i]+BASE-1,ages[i]+dt//SCALE)
            if r in (1,2):
                written[2*c+g] = True
        n = 0
        for a,r in reversed(tuple(zip(ages,self.radix,strict=True))):
            n = n*r+max(0,a-BASE)
        check(n < self.states)
        packed = n.to_bytes(len(self.packed),'little')
        y = self.original.run(events)
        self.packed = packed
        return y

    def converted(self,page):
        decoded,_ = self.kernel.bridge(page,self.original,Fraction(1))
        if self.raw is not None:
            check(decoded==self.raw)
        new = make_engine(self.kernel,decoded)
        fields = list(STATE.unpack(self.original.state))
        fields[1] = new.identity
        for i,a in enumerate(self.ages()):
            fields[i+3] = (fields[i+3]&1023)|(a<<10)
        new.state = STATE.pack(*fields)
        validate_state(new)
        return new


def record(ages):
    # Equal total time, count, max and gcd across all combinations.
    rows = [(0,0,0,1075),(0,0,0,1)]
    previous = 1075
    for i,t in sorted(enumerate(ages),key=lambda item:-item[1]):
        c,g = divmod(i,2)
        rows.extend(((c,g,2,previous-t),(c,g,3,0)))
        previous = t
    rows.append((0,0,0,previous))
    return [(c,g,r,dt*SCALE) for c,g,r,dt in rows]


def corpus(targets):
    low = [BASE]*64
    yield low,None
    for i in range(64):
        for t in range(BASE+1,targets[i//2]+2):
            ages = low.copy()
            ages[i] = t
            yield ages,i
    yield [1075]*64,None
    rng = np.random.default_rng(731048)
    for limit in (17,1076):
        for _ in range(24):
            yield rng.integers(BASE,limit,size=64).tolist(),None


def revised_target(kernel,bits,page,targets):
    # Undo only the deadline while retaining the new time scale.
    c = next(c for c,t in enumerate(targets) if horizon(c)>=BASE and t<horizon(c))
    samples = (max(BASE,targets[c]+1),16)
    expected = []
    actual = {k:[] for k in ('known','unknown','exact')}
    snapshots = {k:set() for k in actual}
    for t in samples:
        ages = [BASE]*64
        ages[2*c:2*c+2] = [t,t]
        x = record(ages)
        query = [(c,1,0,0)]
        replay = Engine(kernel.events,bits)
        replay.run([(i,g,r,dt//SCALE) for i,g,r,dt in x])
        expected.append(int(replay.run(query)[0,0]))
        for mode in actual:
            aux = JointSide(kernel,bits,mode,page if mode=='known' else None)
            aux.feed(x)
            snapshots[mode].add((aux.original.state,aux.packed))
            output = aux.converted(page)
            # Negative control. Discard the known-only guarantee and try using
            # its state on a larger original cutoff, with the proper model ID.
            reverted = Engine(kernel.events,bits)
            reverted.state = reverted.cold[:40]+output.state[40:]
            actual[mode].append(int(reverted.run(query)[0,0]))
    assert expected==actual['unknown']==actual['exact']==[1,2]
    assert actual['known']==[1,1] and len(snapshots['known'])==1
    return dict(context=c,limited_cutoff=targets[c],restored_cutoff=horizon(c),
                ages=samples,expected=expected,actual=actual)


def run(w):
    bits = np.fromfile(w/'binding/events.u8','u1')
    assert sha(bits.tobytes())==ACTUAL
    seed = (w/'expiry/robust0.u8').read_bytes()
    targets = np.random.default_rng(103183).permutation(np.tile(np.arange(16),2)).tolist()
    with tempfile.TemporaryDirectory(dir=D) as td:
        os.environ['TMPDIR'] = tempfile.tempdir = td
        path = Path(td)
        kernel = Kernel(w/'deps',path)
        with Owner(path/'source.sqlite',kernel.policy,seed=seed) as owner:
            train(owner,targets,'one')
            page = owner.snapshot()
            first = JointSide(kernel,bits,'known',page)
            assert durations(first.raw)==targets
            assert first.states==math.factorial(8)**4
            expected = dict(known=62,unknown=192,exact=644)
            starts,summaries,all_exact = set(),set(),set()
            labels = {name:dict(bits=n,bytes=(n+7)//8,wrong_hidden=0,wrong_futures=0)
                      for name,n in expected.items()}
            profiles = {name:set() for name in expected}
            rng = np.random.default_rng(671103)
            cases = witnesses = reads = 0
            for ages,distinguished in corpus(targets):
                records = record(ages)
                gaps = [x[3] for x in records]
                summaries.add((len(gaps),sum(gaps),max(gaps),math.gcd(*gaps)))
                baseline = make_engine(kernel,first.raw)
                baseline.run([(c,g,r,dt//SCALE) for c,g,r,dt in records])
                initial = baseline.state
                if initial in all_exact:
                    raise AssertionError('reference collision')
                all_exact.add(initial)
                if distinguished is not None:
                    c,g = divmod(distinguished,2)
                    future = [(c,g^1,4,0)]+[(c,g,0,1)]*7
                    want = baseline.run(future)
                    assert want[:,0].tolist()==[1 if ages[distinguished]+j<=targets[c] else 2
                                                for j in range(8)]
                    assert any(int(a)!=(1 if BASE+j<=targets[c] else 2)
                               for j,a in enumerate(want[:,0]))
                    witnesses += 1
                else:
                    future = rng.integers(0,[32,2,5,2],(256,4)).tolist()
                    want = baseline.run(future)
                reads += len(want)
                cases += 1
                for name,width in expected.items():
                    aux = JointSide(kernel,bits,name,page if name=='known' else None)
                    assert aux.width==width
                    for i in range(0,len(records),17):
                        aux.feed(records[i:i+17])
                    starts.add(aux.original.state)
                    profiles[name].add(aux.packed)
                    after = aux.converted(page)
                    labels[name]['wrong_hidden'] += int(after.state!=initial)
                    labels[name]['wrong_futures'] += int(not np.array_equal(after.run(future),want))
            assert len(starts)==len(summaries)==1 and witnesses==112
            for name,seen in profiles.items():
                labels[name]['observed_side_codes'] = len(seen)
                assert labels[name]['wrong_futures']==0
            assert labels['exact']['wrong_hidden']==0 and len(profiles['exact'])==cases
            return dict(physical=ACTUAL,learned=sha(first.raw),core=kernel.identity['core'],
                        old_snapshots=len(starts),common=next(iter(summaries)),
                        joint_apart_witnesses=witnesses,streams=cases,output_rows_per_arm=reads,
                        distinct_replayed_frames=len(all_exact),comparison=labels,
                        unsupported_undo=revised_target(kernel,bits,page,targets))


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,indent=1))
