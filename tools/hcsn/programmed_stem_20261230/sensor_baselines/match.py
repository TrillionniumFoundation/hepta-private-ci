"""Exact program order, no matrix files. F32 keys and queries, F64 dot products."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
UP = HERE.parent/'sensor_tiers'
PINS = {'bank.py':'05ec8a856762218e974e1dff49c8d78c6a57be034cc3171d503e6d0f609ee84d',
        'scan.py':'0f99eaa5e9ff3b69e6ccc6bbcfba4e063b2a8b34595fd5ab9740e1fee387cb18',
        'AUDIT.json':'f1fa87b3013d57e0ed1cbb1f44b704fdacd157d835ec3a4e4cdd9899398555d8'}
for name,pin in PINS.items():
    if sha256((UP/name).read_bytes()).hexdigest()!=pin:
        raise ValueError('changed source '+name)
sys.path.insert(0,str(HERE.parent))
from sensor_tiers import bank as B,scan as S
from sensor_tiers.bank import D,check
for module in (B,S):
    check(Path(module.__file__).resolve().parent==UP)
WIDTHS = dict(full=384,attention=144,raw=128)
MODES = tuple(D.MODES)
CONTROLS = ('aligned','shift_pen','shift_optical','shift_voice','three_distinct','shuffle')
PANEL_SIZES = [500,480,480,240]
AUDIT = json.loads((UP/'AUDIT.json').read_bytes())['versions']
N = sum(PANEL_SIZES)


def digest(x):
    return sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def field(x,mode):
    check(x.shape[1:]==(8,16))
    y = B.kernel(x) if mode=='full' else D.field(x,mode)
    check(y.dtype==np.dtype('<f4') and y.shape==(len(x),WIDTHS[mode]))
    check(np.isfinite(y).all() and np.max(abs(np.linalg.norm(y,axis=1)-1))<2e-6)
    if mode=='raw':
        z = x.reshape(len(x),128).astype(np.float64)
        z /= np.linalg.norm(z,axis=1,keepdims=True)
        check(np.max(abs(y-z))<2**-23)
    return np.ascontiguousarray(y)


def inputs(folder):
    panels,pins = S.data_panels(folder)
    check([len(v[0]) for v in panels]==PANEL_SIZES)
    rows = [r for batch,_ in panels for r in batch]
    y = np.array([z[0] for _,m in panels for z in m])
    x = (B.pen_features(np.stack([r.pen for r in rows])/50.-1),
         D.optical(np.stack([r.optical for r in rows])),D.voice([r.voice for r in rows]))
    return panels,pins,y,x


def buffers():
    return np.full((3,N,10),-np.inf,dtype='<f8'),np.full((3,N,10),-1,dtype='<i8')


def compare(results,other,gold):
    info,pred = results
    change = S.compare(info,pred,other,gold)
    output = []
    start = 0
    for j,p in enumerate(change['panels']):
        n = PANEL_SIZES[j]
        y = gold[start:start+n]
        current,old = pred[j],other[1][j]
        def aligned(q):
            matched = np.all(q==y,axis=0)
            agreed = np.all(q==q[0],axis=0)&(q[0]>=0)
            return matched,agreed&~matched
        gains = []
        for a,b in zip(aligned(current),aligned(old),strict=True):
            gains.extend([int(np.sum(a&~b)),int(np.sum(b&~a))])
        gains.extend([p['gain'],p['extra_harm']])
        by = [[p['by_sensor'][m][k] for k in ('gains','losses','changed')] for m in MODES]
        output.append([by,gains,[p['panel_change'][k] for k in CONTROLS]])
        start += n
    return output


def panel_counts(item):
    return [[item['sensors'][m] for m in MODES],item['aligned'],item['harm'],
            [[item['controls'][name][k] for k in ('correct','harm')] for name in CONTROLS]]


def audit(r,prefix):
    old = AUDIT[prefix]['decisions']['f64']
    return dict(
        counts=all((x['sensors'],x['aligned'],x['harm'])==(y['sensors'],y['matched'],y['harm'])
                   for x,y in zip(r,old,strict=True)),
        ranks=all(x['rank_digest']==y['rank'] for x,y in zip(r,old,strict=True)),
        decisions=all(x['controls'][key]['sha256']==y['outcomes'][key]
                      for x,y in zip(r,old,strict=True) for key in CONTROLS))


class Scan:
    def __init__(self,mode,x):
        self.mode = mode
        self.query = [field(part,mode).astype('<f8') for part in x]
        self.top,self.ids = buffers()
        self.identity,self.origin_ids = buffers()
        self.used = self.nz = self.rows = 0
        self.chain = sha256()
        self.initial = self.prev = None
        self.width = WIDTHS[mode]

    def add(self,shard,m,batches,counts,base):
        w = np.stack([field(x,self.mode) for x in batches],axis=1).reshape(-1,self.width)
        check(len(w)==B.ROWS[m]*B.GROUP)
        self.chain.update(w.tobytes())
        self.rows += len(w)
        self.nz += int(np.count_nonzero(w))
        scores = self.query[m]@w.astype('<f8').T
        self.used += scores.size
        check(np.isfinite(scores).all())
        if shard==0:
            S.inspect_table(scores[:,::B.GROUP],self.identity[m],counts,0,self.origin_ids[m])
        S.inspect_table(scores,self.top[m],counts*B.GROUP,base,self.ids[m])

    def evaluate(self,prefix,panels,gold,op,main=None):
        first = prefix=='identity'
        top,ids = (self.identity,self.origin_ids) if first else (self.top,self.ids)
        check(np.isfinite(top).all() and ids.min()>=0)
        check(np.all(self.top>=self.identity))
        result = S.score(top,panels,gold,op)
        r,p = result
        scores = sorted_gaps(top)
        row_count = sum(B.ROWS) if first else self.rows
        scalars = row_count*self.width
        leader_ids = np.take_along_axis(ids,np.argmax(top,axis=2)[:,:,None],axis=2)
        table = dict(width=self.width,rows=row_count,key_scalars=scalars,
            f32_bytes=scalars*4,dots=N*row_count,mac=N*scalars,
            score_sha256=digest(top),panels=[panel_counts(item) for item in r],
            minimum_gaps=scores,
            rank_sha256=sha256(''.join(a['rank_digest'] for a in r).encode()).hexdigest(),
            outcome_sha256=sha256(''.join(a['controls'][k]['sha256'] for a in r
                                          for k in CONTROLS).encode()).hexdigest())
        if first:
            self.initial = result
        else:
            check(self.used==N*self.rows)
            table.update(nonzero=self.nz,key_sha256=self.chain.hexdigest(),ids_sha256=digest(ids),
                distinct_winners=len(np.unique(leader_ids)),
                chosen_class_keys=len(np.unique(ids)),vs_previous=compare(result,self.prev,gold),
                vs_identity=compare(result,self.initial,gold))
            if self.mode=='full':
                ref = AUDIT[prefix]
                a = audit(r,prefix)
                a.update(scores=ref['score64']==digest(top),addresses=ref['addresses64']==digest(ids))
                table['prior_f64_match'] = a
        if main is not None:
            table['vs_full'] = compare(result,main,gold)
        self.prev = result
        return table,result


def sorted_gaps(top):
    delta = np.diff(np.sort(top,axis=2),axis=2)
    return dict(minimum_pair=delta.min(axis=(1,2)).tolist(),
                minimum_top=delta[:,:,-1].min(axis=1).tolist(),
                uncertain_top=(delta[:,:,-1]<=2**-32).sum(axis=1).tolist(),
                uncertain_rank=(delta.min(axis=2)<=2**-32).sum(axis=1).tolist())


def run(folder):
    check(B.GROUP==8 and B.ROWS==(540,1080,90) and B.SIZES=={19:'0.1B',95:'0.5B',190:'1B'})
    check(MODES==('pen','optical','voice'))
    panels,pins,gold,x = inputs(folder)
    raw,labels = B.basis()
    classes = [np.bincount(y) for y in labels]
    check(all(np.array_equal(np.repeat(np.arange(10),c),y)
              for c,y in zip(classes,labels,strict=True)))
    op = S.S.PulseGate()
    runs = {mode:Scan(mode,x) for mode in WIDTHS}
    outputs = {}
    signals = sha256()
    programs = sha256()
    for i in range(190):
        start = i*B.SHAPE[0]
        params = [B.parameters(i*B.GROUP+k) for k in range(B.GROUP)]
        programs.update(np.asarray(params,dtype='<f8').tobytes())
        for m,fn in enumerate((B.pen_program,B.optical_program,B.voice_program)):
            batch = [fn(parameter,raw[m]) for parameter in params]
            for x0 in batch:
                signals.update(np.asarray(x0,dtype='<f8').tobytes())
            for processor in runs.values():
                processor.add(i,m,batch,classes[m],start)
            start += B.ROWS[m]*B.GROUP
        check(start==(i+1)*B.SHAPE[0])
        if i and (i+1)%19==0:
            print('blocks',i+1,flush=True,file=sys.stderr)
        if i==0 or i+1 in B.SIZES:
            prefix = 'identity' if i==0 else B.SIZES[i+1]
            group = dict(programs=1 if i==0 else (i+1)*B.GROUP,fields={})
            if i:
                group.update(programs_sha256=programs.hexdigest(),drives_sha256=signals.hexdigest())
            full = None
            for mode,processor in runs.items():
                table,state = processor.evaluate(prefix,panels,gold,op,full)
                if mode=='full':
                    full = state
                group['fields'][mode] = table
                print(prefix,mode,table.get('prior_f64_match'),table['minimum_gaps'],
                      flush=True,file=sys.stderr)
            outputs[prefix] = group
    return dict(schema='hepta.sensor-baselines.v1',source=PINS,data=pins,versions=outputs,
                sensors=list(MODES),controls=list(CONTROLS),sizes=PANEL_SIZES,
                classes=[x.tolist() for x in classes],hia_calls=op.op.calls,
                dtype='F32 keys and queries with F64 dot products',
                authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
