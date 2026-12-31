"""One transient Q32 pair in a private F32 HCSN column. No event labels or scoring."""
from copy import copy
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from threading import Lock
import json
import sys
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from timed_transfer import model, clock, f, h, need, SOURCE
from star_bank import VM

Q = 1 << 32
COL = 76
ROWS = np.array([2,675,542,417,87,929,850,176,840,107,909,431,329,687,166,689])
UNIT = 1/4096
FRONT = 'blocks.0.'


def graph():
    """Two independent HIA v9 entry points. The decoder has no proposal input."""
    d = h.d
    def fn(name, forward):
        fields = lambda names: [d._typed(x) for x in names]
        names = ['near','far'] if forward else ['d'+str(i) for i in range(16)]
        params = fields(names)
        args = ['v'+str(i) for i in range(len(names))]
        b = d._Builder('g')
        checks = [b.range_ok(s, Q-1 if forward else 15) for s in names]
        if forward:
            checks.extend([b.emit('compare.ge','near','far'), b.emit('compare.ge','far',b.k(1))])
        bad = dict(target='bad',args=[])
        entry = dict(id='entry',params=params,ops=b.ops,term=dict(op='branch',
            cond=b.all(*checks),then=dict(target='work',args=names),**{'else':bad}))
        b = d._Builder('p')
        ret = []
        if forward:
            for v in args:
                for j in range(8):
                    ret.append(b.emit('int.rem.checked',v,b.k(16)))
                    if j < 7:
                        v = b.emit('int.div.checked',v,b.k(16))
            term = dict(op='ret',values=ret)
            tail = []
        else:
            for i in [0,8]:
                v = args[i+7]
                for p in reversed(args[i:i+7]):
                    v = b.add(b.emit('int.mul.checked',v,b.k(16)),p)
                ret.append(v)
            ok = b.all(b.emit('compare.ge',ret[0],ret[1]),b.emit('compare.ge',ret[1],b.k(1)))
            term = dict(op='branch',cond=ok,then=dict(target='done',args=ret),**{'else':bad})
            out = ['hi','lo']
            tail = [dict(id='done',params=fields(out),ops=[],term=dict(op='ret',values=out))]
        work = dict(id='work',params=fields(args),ops=b.ops,term=term)
        trap = dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))
        return dict(name=name,params=params,returns=['i64']*len(ret),entry='entry',
                    effects=['trap'],blocks=[entry,work,*tail,trap])
    return dict(schema='hepta.hia.program.v9',module='q32port',exports=['pack','decode'],
                functions=[fn('pack',True),fn('decode',False)])


def _call(program, name, fields, deny=False):
    try:
        r = VM.execute_program(program,name,fields,max_steps=512)
    except Exception as e:
        need(deny and getattr(e,'code',None)=='bounds','unexpected VM failure')
        return
    need(not deny and r['status']=='returned' and r['word_bits']==64 and
         r['program_sha256']==program.sha256,'port HIA')
    return r['values']


def _compile():
    raw = json.dumps(graph(),sort_keys=True,separators=(',',':')).encode('ascii')
    p = VM.verify_program(raw)
    need(p.canonical_bytes==raw,'canonical')
    for v in [[1,1],[Q-1,1],[Q-1,Q-1],[0xFEDCBA98,0x76543210]]:
        digits = _call(p,'pack',v)
        need(digits==[(x>>(4*i))&15 for x in v for i in range(8)],'HIA digits')
        need(_call(p,'decode',digits)==v,'HIA inverse')
    for bad in [[0,0],[1,2],[Q,1],[1,-1]]:
        _call(p,'pack',bad,True)
    for bad in [[0]*16,[0]*8+[1]*8,[-1]+[1]*15,[16]+[1]*15]:
        _call(p,'decode',bad,True)
    return p


def _domain(cell):
    # Preserve even the inactive STAR and Walsh addresses.
    null = np.zeros((33,32),dtype='<f4')
    for i,pair in enumerate(list(combinations(range(16,31),2))[72:]):
        null[i,list(pair)] = -1/np.sqrt(2.)
    protected = f.protected(cell)
    groups = (protected[:1017],protected[1017:-32],protected[-32:],f.codes(),clock.tags(),
              h.m.codes(2048)[1017:].astype('<f4'),null)
    need([len(x) for x in groups]==[1017,129,32,72,4,1031,33],'protected set')
    return groups


def _sweep(cell, groups):
    # Include every latent dimension and preserve the legacy address batch sizes.
    total = sha256()
    for g in groups:
        for i in range(0,len(g),128):
            latent = h.m.dense_history(cell.w,cell.cfg,g[i:i+128,None])[:,0]
            need(latent.dtype==np.dtype('<f4') and latent.shape[1]==1024,'cold shape')
            total.update(np.ascontiguousarray(latent))
    return total.hexdigest()


def _prepare(base, request, groups):
    cfg = base.cfg
    need(cfg.layers==24 and cfg.width==1024 and len(base.x)==1017,'trunk')
    need(0 < cfg.effective_residual_scale <= 1 and 0 <= cfg.rms_eps <= .001,'scale')
    need(not np.any(base.w['input_projection.bias']),'origin')
    cell = copy(base)
    cell.w = {}
    for name,v in base.w.items():
        view = v.view()
        view.flags.writeable = False
        cell.w[name] = view
    def private(label):
        key = FRONT+label
        cell.w[key] = base.w[key].copy()
        return cell.w[key]
    w,b,a,out = map(private,('gate.weight','gate.bias','drive.bias','out.weight'))
    for name in ('drive','gate','time'):
        for attr in ('weight','bias'):
            need(not np.any(cell.w[FRONT+name+'.'+attr][COL]),'occupied channel')
    need(not np.any(out[:,COL]) and not np.any(out[ROWS]) and
         not np.any(cell.w[FRONT+'out.bias'][ROWS]),'occupied output')
    need(len(set(ROWS.tolist()))==16 and not set(ROWS).intersection(f.OUT),'address alias')
    P = base.w['input_projection.weight'].astype(float)
    inv = np.linalg.solve(P.T@P,P.T)
    w[COL] = 76*np.sqrt(1/64+cfg.rms_eps)*(request[0].astype(float)@inv)
    b[COL] = -64.
    a[COL] = .55
    for v in (w,b,a,out):
        v.flags.writeable = False
    z = np.vstack((*groups,request)).astype(float)
    Y = z@P.T
    Z = Y/np.sqrt((Y*Y).mean(1,keepdims=True)+cfg.rms_eps)
    G = Z@w[COL].astype(float)+float(b[COL])
    peak,low,on = float(G[:-1].max()),float(G[:-1].min()),float(G[-1])
    norm = np.linalg.norm
    need(float(abs(norm(z,axis=1)-1).max())<1e-6 and norm(P)<23 and
         norm(P,axis=1).max()<1.01 and norm(Y,axis=1).min()>3.99 and
         norm(w[COL].astype(float))<2.6,'projection')
    need(peak < -44.8 and low > -87 and abs(on-12)<.01,'gate gap')
    minimum = float(abs(Y[:-1,ROWS]).min())
    need(minimum>.0004,'projection margin')
    # The cold probe must not also select a previously active channel.
    old_g = w[:COL].astype(float)@Z[-1]+b[:COL].astype(float)
    need(float(old_g.max()) < -51.8 and not np.any(out[:,COL+1:]) and
         not np.any(cell.w[FRONT+'out.bias']) and np.linalg.norm(out.astype(float))<10000,
         'front interference')
    gain = np.float32(f.scale(base)*UNIT/f.UNIT)
    need(0 < gain < .002,'gain')
    drive = np.full((1,1,1),.55,dtype='<f4')
    cold = float(f.r.flow(drive,np.zeros_like(drive))[0,0,0])
    amplitude = cfg.effective_residual_scale*6*(cold-.375)*float(gain)/UNIT
    need(.9999 < amplitude < 1.0001,'calibration')
    # Even accounting for different F32 dot-product orderings and rounding.
    half_gap = 2.**-37
    leak = 6.2*15*float(gain)*cfg.effective_residual_scale*np.exp(peak+.1)
    need(leak < half_gap/8,'unprotected output')
    # Check the only later block allowed to touch these rows. The remaining
    # layers must execute even though their residuals here are identically zero.
    for i in range(1,24):
        key = 'blocks.'+str(i)+'.out.'
        need(not np.any(cell.w[key+'bias'][ROWS]),'later bias')
        if i>1:
            need(not np.any(cell.w[key+'weight'][ROWS]),'later output')
    reuse = cell.w['blocks.1.out.weight'][ROWS].astype(float)
    wg = cell.w['blocks.1.gate.weight'][7:].astype(float)
    bg = cell.w['blocks.1.gate.bias'][7:].astype(float)
    legacy_peak = float((wg@Z[-1]+bg).max())
    need(not np.any(reuse[:,:7]) and norm(wg,axis=1).max()<1.6 and
         legacy_peak < -23.9,'later gates')
    late = float(6.2*cfg.effective_residual_scale*np.exp(-23)*abs(reuse).sum(1).max()/UNIT)
    need(late<.1,'later leakage')
    return cell,gain,dict(protected=len(z)-1,minimum=minimum,half_gap=half_gap,
        leak=float(leak),amplitude=float(amplitude),peak=peak,low=low,on=on,legacy_peak=legacy_peak,
        later_in_units=late,unit=UNIT,gain=float(gain),column=COL,rows=ROWS.tolist())


class Port:
    """Serial checked replacement. An edit returns a decoded list only after undo."""
    def __init__(self, base):
        self._lock = Lock()
        self._parent = base
        self._pin = base.digest()
        self._program = _compile()
        self._x = np.zeros((1,32),dtype='<f4')
        self._x[0,[5,6]] = -1/np.sqrt(2.)
        self._x.flags.writeable = False
        self._origin = self._x[0].astype(float)@base.w['input_projection.weight'][ROWS].astype(float).T
        self._groups = _domain(base)
        self._cell,self._gain,self._bounds = _prepare(base,self._x,self._groups)
        self._blank = self._cell.digest()
        self._out = f.matrix(self._cell)
        self._empty = self._out[ROWS,COL].copy()
        self._sweep = _sweep(base,self._groups)
        self._star = f.read(base)[0]
        self._timer = clock.read(base)[0]
        need(sha256(self._timer).hexdigest()==h.frozen('theta_age_hia.json')['weights'],'timer binding')
        self._actions = base.actions()
        self._check_old()
        z,err = self._read_digits()
        need(not any(z),'not empty')
        _call(self._program,'decode',z,True)
        peak = [Q-1,Q-1]
        self._probe_error = err
        for i,v in enumerate((peak,[1,1],[0xFEDCBA98,0x76543210])):
            ans,delta,_ = self._roundtrip(v,probe=(i==0))
            need(ans==v,'physical control')
            self._probe_error = max(self._probe_error,delta)
        self._verify()
        self._success = self._denied = self._restored = self._writes = 0
        self._maxerr = 0.
        self._order = sha256()

    def _read_digits(self):
        # The only data input is a fixed independent, cold, unit probe.
        a = h.m.dense_history(self._cell.w,self._cell.cfg,self._x[:,None])[:,0]
        raw = (a[0,ROWS].astype(float)-self._origin)/UNIT
        bits = np.rint(raw)
        err = float(abs(raw-bits).max())
        need(np.isfinite(raw).all() and err<.25 and bits.min()>=0 and bits.max()<=15,
             'ambiguous Q32 read')
        return bits.astype(np.int64).tolist(),err

    def _check_old(self):
        need(_sweep(self._cell,self._groups)==self._sweep,'legacy bit drift')
        need(np.array_equal(f.read(self._cell)[0],self._star),'STAR drift')
        need(np.array_equal(clock.read(self._cell)[0],self._timer),'timer drift')
        need(self._cell.actions()==self._actions,'action drift')

    def _write(self, values):
        self._out.flags.writeable = True
        try:
            self._out[ROWS,COL] = values
        finally:
            self._out.flags.writeable = False

    def _roundtrip(self, proposal, probe=False):
        encoded = _call(self._program,'pack',proposal)
        payload = np.asarray(encoded,dtype='<f4')*self._gain
        self._empty_check()
        try:
            self._write(payload)
            if probe:
                self._check_old()
            observed,err = self._read_digits()
            result = _call(self._program,'decode',observed)
            need(result==proposal,'Q32 mismatch')
            changes = int(np.count_nonzero(payload.view('<u4')!=self._empty.view('<u4')))
        finally:
            self._write(self._empty)
            self._empty_check()
        return result,err,changes

    def _empty_check(self):
        need(not self._out.flags.writeable and
             self._out[ROWS,COL].tobytes()==self._empty.tobytes(),'undo')

    def _verify(self):
        self._empty_check()
        need(self._cell.digest()==self._blank and self._parent.digest()==self._pin,'ancestry')
        SOURCE.check()

    def edit(self, pair):
        with self._lock:
            try:
                need(type(pair) is list and len(pair)==2 and
                     all(type(v) is int and -(1<<63)<=v<(1<<63) for v in pair),'two i64')
                ans,err,n = self._roundtrip(pair.copy())
            except Exception:
                self._denied += 1
                raise
            self._maxerr = max(self._maxerr,err)
            self._writes += n
            self._success += 1
            self._restored += 1
            self._order.update(np.asarray(ans,dtype='<u4').tobytes())
            return ans

    def report(self):
        with self._lock:
            self._verify()
            self._check_old()
            return dict(parent=self._pin,empty=self._blank,hia=self._program.sha256,
                edits=self._success,denied=self._denied,restored=self._restored,
                changed_floats=self._writes,undo_floats=self._writes,
                max_error=self._maxerr,order_u32le=self._order.hexdigest(),
                controls=dict(hia_valid=8,hia_invalid=8,physical_pairs=3,empty_denied=1,
                              max_error=self._probe_error),
                layers=self._cell.cfg.layers,protection={**self._bounds,'latent_sha256':self._sweep})


def smoke(path):
    np.seterr(over='raise',invalid='raise')
    parent = model.bind(path)
    base,_ = clock.attach(parent)
    need(base.digest()==h.frozen('timed_cell.json')['output'],'timer parent')
    port = Port(base)
    for bad in [[0,0],[1,2],[Q,1],[-1,0],[True,1],[1.,1],[]]:
        try:
            port.edit(bad)
        except ValueError:
            continue
        raise AssertionError('invalid accepted')
    x = [0x89abcdef,0x12345678]
    need(port.edit(x)==x,'smoke')
    out = port.report()
    need(out['edits']==out['restored']==1 and out['denied']==7,'counts')
    need(parent.digest()==h.frozen('timed_cell.json')['source'],'source')
    return out


if __name__=='__main__':
    if sys.argv[1:]==['--graph']:
        p = _compile()
        SOURCE.check()
        print(json.dumps(dict(hia=p.sha256,valid=8,invalid=8),sort_keys=True))
    else:
        need(len(sys.argv)==3 and sys.argv[1]=='--smoke','--smoke CHECKPOINT | --graph')
        print(json.dumps(smoke(Path(sys.argv[2])),sort_keys=True,separators=(',',':')))
