"""Three isolated invocations. Freeze protocol, write weights on UCI, then score fixed packets."""
import os
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[name]='1'
from hashlib import sha256
import sys,json,base64,zlib
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import phase_packets as c
import phase_data as data
import phase_core as p
import phase_bounds as proof

SOURCES=('phase_core.py','phase_bench.py','hia_q38.py','hia_q38.hepta','phase_data.py',
         'phase_packets.py','phase_bounds.py','phase_transfer.py')
NAMES=('state','wrong_phase','no_compensation','ideal_projection','blocks','nearest','grid8',
       'means16','lift16','inverse8','routed','state_regression','top64','zig64','zig128','zig192',
       'uniform6','dyadic6')


def sha(blob):return sha256(blob).hexdigest()


def protocol():
    return dict(source_commit='79a9ef540434f481045382376c270f1b18362b1d',
        original_sha={k:sha((ROOT/k).read_bytes()) for k in SOURCES},
        data={'digits.csv.gz':data.DIGITS,'zip.test.RData':data.USPS},
        settings=dict(packet_bytes=192,train_mod7=[0,1],update_mod7=[2,3,4],hold_mod7=[5,6],
           external='all 2007 postal digits, previously exposed to another model',
           alternate='bilinear resize, same images, not independent',
           rule='one unconditional clip then 16-grid projection published only after update gate',
           operational='mean MSE and F improve, wins > losses, no per-item loss over 1e-12 on update',
           extra='fixed DCT8 lift, grid inverse, coded route, separate LS and equal-bit controls',
           baselines=NAMES,training_in_main_weights=0,gradient_steps=0,service_actions=0))


def verify():
    raw=(ROOT/'transfer_protocol.json').read_bytes()
    p.check(json.loads(raw)==json.loads(json.dumps(protocol())),'frozen inputs')
    return sha(raw)


def summarize(x,y,old):
    p.check(x.shape==y.shape and np.isfinite(y).all(),'output')
    err=np.mean((x-y)**2,axis=1)
    u=-.25-err
    v=float(u.var())
    return dict(mse=float(err.mean()),F=float(u.mean()-.1*v/(np.sqrt(1+v)+1)),
        wins=int(np.sum(err<old)),losses=int(np.sum(err>old)),ties=int(np.sum(err==old)),
        worst=float((err-old).max()),over_1e12=int(np.sum(err-old>1e-12)),
        exact=int(np.sum(np.max(np.abs(x-y),axis=1)==0)))


def pack_matrix(a):
    raw=np.asarray(a,dtype='<f8').tobytes()
    return dict(sha256=sha(raw),shape=list(a.shape),zlib_base64=base64.b64encode(zlib.compress(raw,9)).decode())


def unpack_matrix(b):
    raw=zlib.decompress(base64.b64decode(b['zlib_base64']))
    p.check(sha(raw)==b['sha256'],'weight')
    return np.frombuffer(raw,dtype='<f8').reshape(b['shape'])


def encode(x):
    s=c.Integer().encode(x,c.W)
    packet=c.words(s)
    p.check(len(packet)==len(x)*192 and np.array_equal(c.restore(packet),s),'old bytes')
    return packet


def fit():
    pin=verify()
    a=data.expand(data.uci('train'))
    ca=encode(a)
    h=c.coeff(ca)
    # Additional data-dependent comparator. Fixed old decoder and proposed projector
    # never use these learned weights.
    init,_,rank,_=np.linalg.lstsq(h,a,rcond=None)
    p.check(rank==64,'state regressor')
    b=data.expand(data.uci('update'))
    cb=encode(b)
    hb=c.coeff(cb)
    old=c.legacy(cb)
    y=old@c.P16
    err=np.mean((old-b)**2,1)
    now=summarize(b,y,err)
    baseline=summarize(b,old,err)
    p.check(now['mse']<baseline['mse'] and now['F']>baseline['F'] and
            now['wins']>now['losses'] and now['over_1e12']==0,'refuse')
    # One additive normal-equation correction using only old moments and new bank.
    gram=h.T@h+hb.T@hb
    rhs=h.T@(a-h@init)+hb.T@(b-hb@init)
    updated=init+np.linalg.solve(gram,rhs)
    p.check(np.max(np.abs(gram@updated-h.T@a-hb.T@b))<1e-8,'one shot')
    return dict(protocol=pin,train=len(a),update=len(b),train_packet=sha(ca),update_packet=sha(cb),
                before=baseline,after=now,rank=int(rank),projector=p.digest(c.P16),
                lift=p.digest(c.LIFT),inverse=p.digest(c.INVERSE),old_read=p.digest(c.A*c.SCALE),
                initial_regression=p.digest(init),pooled=pack_matrix(updated),commit=True)


def compare(x,reg):
    n=len(x)
    old=encode(x)
    s=c.legacy(old)
    errors=np.mean((s-x)**2,axis=1)
    values={}
    digests={}
    def emit(k,y,b=None):
        if b is not None:
            p.check(len(b)==192*n,'bit budget')
            digests[k]=sha(b)
        values[k]=summarize(x,y,errors)
    emit('state',s,old)
    emit('wrong_phase',p.decode(c.restore(old),c.A*c.SCALE*((-1.)**np.arange(64))[:,None],'image'),old)
    plain=c.words(c.Integer().encode(x,c.PLAIN))
    emit('no_compensation',c.legacy(plain),plain)
    proj=c.clip((x@c.A.T)@c.A)
    emit('ideal_projection',proj)
    err=float(np.max(np.abs(s-proj)))
    bound=(1+.5/64)*(1-c.D**28)/(1-c.D)/c.Q*np.abs(c.A*c.SCALE).sum(0).max()
    p.check(err<bound+1e-10,'old analytic bound')
    for name,mean in [('blocks',True),('nearest',False)]:
        blocks=p.block64(x,'image',mean)
        ids=[k[0] for k in np.array_split(np.arange(28),8)]
        cells=blocks.reshape(n,28,28)[:,ids,:][:,:,ids].reshape(n,64)
        b=c.words(np.rint(cells*(1<<23)).astype(np.int64))
        mapping=np.repeat(np.arange(8),[len(k) for k in np.array_split(np.arange(28),8)])
        y=(c.restore(b)/(1<<23)).reshape(n,8,8)[:,mapping,:][:,:,mapping].reshape(n,784)
        emit(name,y,b)
    for k,y in zip(('means16','lift16','inverse8'),c.outputs(old)[1:]):emit(k,y,old)
    emit('state_regression',c.clip(c.coeff(old)@reg),old)
    b=c.routed(old,x)
    recovered,routes=c.split_route(b)
    p.check(recovered==old,'in-band state')
    emit('routed',c.decode_route(b),b)
    p.check(values['routed']['over_1e12']==0,'operational rollback')
    # All 784 modes were encoded, only 64 retained with support addresses.
    state=c.Integer().encode(x,c.FW)
    b=c.top64(state)
    emit('top64',c.decode_top(b),b)
    for width in (64,128,192):
        b=c.zig(x,width)
        emit('zig'+str(width),c.decode_zig(b,width),b)
    for name,method in [('grid8','grid8'),('uniform6','uniform'),('dyadic6','dyadic')]:
        b=c.pixels(x,method)
        emit(name,c.decode_pixels(b,method),b)
    p.check(set(values)==set(NAMES),'all arms')
    off=x-x@c.P16
    mis=s-s@c.P16
    gain=errors-np.mean((x-s@c.P16)**2,1)
    formula=np.mean(mis**2-2*mis*off,1)
    p.check(np.max(np.abs(gain-formula))<1e-12,'identity')
    return dict(n=n,old_vs_projection=err,rounding_bound=float(bound),
           phase_proof=bool(err<=.002),nonnegative_identity_residual=float(np.max(np.abs(gain-formula))),
           distance_to_grid_mse=float(np.mean(off**2)),
           route_counts=np.bincount(routes,minlength=4).tolist(),scores=values,packets=digests)


def main():
    pin=verify()
    w=(ROOT/'transfer_weights.json').read_bytes()
    d=json.loads(w)
    p.check(d['protocol']==pin and d['commit'] and p.digest(c.P16)==d['projector'] and
            p.digest(c.LIFT)==d['lift'] and p.digest(c.INVERSE)==d['inverse'],'commit')
    r=unpack_matrix(d['pooled'])
    results={}
    for label,load in [('hold',lambda:data.uci('hold')),('postal',data.postal)]:
        u=load()
        for shift in (False,True):
            a=compare(data.expand(u,shift),r)
            if not shift:
                p.check(a['scores']['means16']['over_1e12']==0,'nearest protection')
                if label=='hold':p.check(a['scores']['inverse8']['exact']==len(u),'grid inversion')
            results[label+('_bilinear' if shift else '')]=a
    return dict(protocol=pin,weights=sha(w),results=results,python=sys.version.split()[0],
                numpy=np.__version__,original_checkpoint_loaded=False,remote_actions=0)


if __name__=='__main__':
    action={'--freeze':protocol,'--fit':fit,'--score':main}
    print(json.dumps(action[sys.argv[1]](),sort_keys=True,indent=1,allow_nan=False))
