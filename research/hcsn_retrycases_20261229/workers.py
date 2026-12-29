"""Four request-only solvers. This module has no access to task labels or stored predictions."""
from hashlib import sha256
import json
import numpy as np


NAMES = ('A','B','C','D')
SCALES = (None,'0.1B','0.5B','1B')
COSTS = (1,2,3,6)


class Workers:
    def __init__(self, front, repo, patch):
        self.front = front
        self.field = front.Field.read(repo/'tools/hcsn/intent77_20261228')
        src = (repo/'research/hcsn_intent77_20261228/installed.json').read_bytes()
        pin = '39bb90c22f492cebbeb1739e70aad29f3c3566f96fd6e8f7e035d5f4987ff33c'
        assert sha256(src).hexdigest()==pin
        installed = json.loads(src)
        self.pins = {'installed.json':pin,**front.TABLES}
        self.modes = {}
        self.blocks = {}
        for key,d in front.SIZES.items():
            self.modes[key] = front.modes(d)
            for name in ('drive','time'):
                path = patch/key/(name+'.f32')
                assert path.stat().st_size == 154*d*4
                buf = path.read_bytes()
                actual = sha256(buf).hexdigest()
                assert actual == installed[key][name]['after']
                self.pins[f'{key}/{name}.f32'] = actual
                self.blocks[key,name] = np.frombuffer(buf,'<f4').reshape(154,d)
        self.stats = {}

    def _read(self, key, streams):
        # Only the requested items are encoded and scored, including actual D deletions.
        mask = self.field.encode(streams)
        d = self.front.SIZES[key]
        h = (np.sqrt(d/75)*self.front.expanded(mask)@self.modes[key].T).astype('<f4')
        h /= np.sqrt(np.mean(h*h,axis=1,keepdims=True)+1.e-6)
        drive,time = [(h@self.blocks[key,k].T+self.front.bias(k)).reshape(-1,77,2)
                      for k in ('drive','time')]
        # Recover grids from physical reads. The compact program is a check only.
        a = np.rint(drive.astype(float)*40)/40
        t = np.rint((time.astype(float)+2.5)/2)*2-2.5
        a[a==0] = 0.
        a,t = a.astype('<f4'), t.astype('<f4')
        err = max(float(np.max(abs(a-drive))),float(np.max(abs(t-time))))
        assert err<=1.e-4
        ref_a,ref_t = self.front.affine_grid(*self.field.code(mask))
        assert np.array_equal(a,ref_a) and np.array_equal(t,ref_t)
        row = self.stats.setdefault(key,{'physical_reads':0,'grid_verified_words':0})
        row['physical_reads'] += len(streams)
        row['grid_verified_words'] += drive.size+time.size
        if key=='0.5B':
            return a[:,:,0].astype(float)/(1.+np.exp(-t[:,:,0].astype(float)))
        return self.front.pair(a,t).astype(float)

    def _physical(self, key, streams):
        return np.concatenate([self._read(key,streams[i:i+128]) for i in range(0,len(streams),128)])

    def _name_order(self, streams, catalog):
        # Squaring nonnegative cosine preserves comparisons including ties.
        names = [set(self.front.tokens(k)) for k in catalog]
        return np.asarray([[len(p&q)**2/(len(p)*max(1,len(q))) for p in names]
                           for q in map(set,streams)],dtype=float)

    def submit(self, stage, streams, excluded, catalog):
        assert streams and len(streams)==len(excluded)
        if stage==0:
            scores = self._name_order(streams,catalog)
        elif stage==1:
            scores = self._physical(SCALES[stage],streams)
        elif stage==2:
            scores = self._physical(SCALES[stage],streams)
            lexical = self._name_order(streams,catalog)

            def rank(x):
                return 1+(x[:,None,:]>x[:,:,None]).sum(axis=2,dtype=np.int64)

            a,b = rank(scores),rank(lexical)
            # Keep integer numerators and denominators. No floating tie perturbation.
            numer,denom = a+b,a*b
            scores = numer/denom
        elif stage==3:
            flat,stops = [],[]
            for seq in streams:
                flat.append(seq)
                flat.extend(seq[:i]+seq[i+1:] for i in range(len(seq)))
                stops.append(len(flat))
            raw = self._physical(SCALES[stage],flat)
            scores = np.stack([raw[a:b].mean(axis=0) for a,b in zip([0]+stops[:-1],stops)])
        else:
            raise ValueError('stage')
        assert scores.shape==(len(streams),77) and np.isfinite(scores).all()
        output = []
        for j,blocked in enumerate(excluded):
            assert len(set(blocked))==len(blocked)
            scores[j,list(blocked)] = -np.inf
            best = int(np.argmax(scores[j]))
            if stage==2:
                assert all(k in blocked or
                           numer[j,k]*denom[j,best]<numer[j,best]*denom[j,k] or
                           (best<=k and numer[j,k]*denom[j,best]==numer[j,best]*denom[j,k])
                           for k in range(77))
            assert best not in blocked
            output.append(best)
        return output
