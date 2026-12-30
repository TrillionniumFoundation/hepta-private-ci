"""Check 13 measured calibration variants on the same integer path, using synthetic arrays only."""
from pathlib import Path
from hashlib import sha256
import argparse, io, json, sys
import numpy as np
REF='66050d0bc42bd019cb1f23266daa206cce4e6750feee5b3f98044f727c57d8bc'
def need(ok,what):
    if not ok: raise ValueError(what)
def digest(a):
    return sha256(a.tobytes()).hexdigest()
def main(root,profiles):
    sys.path.insert(0,str(root.resolve()))
    import role_stream as rs
    import edge_precision as ep
    rs.verify()
    with np.load(root/'stable_clock.npz',allow_pickle=False) as z:
        base={k:z[k] for k in z.files}
    need(digest(base['time_rows'])==REF,'time identity')
    q=ep.quantize(base['time_rows'],24)
    # A permutation of the 32 amplitude levels in each of 56 positions.
    flat=np.arange(56)[None,:]
    levels=np.arange(32)[:,None]
    grid=(levels*(1+2*(flat%5))+7*flat)%32
    need(all(np.unique(grid[:,i]).size==32 for i in range(56)),'coverage')
    extra=np.random.default_rng(1229).integers(32,size=(8,56),dtype='i8')
    raw=np.vstack((grid,extra)).reshape(-1,4,14)
    events=np.ones((len(raw),4,32),dtype=np.float32)
    events[:,:,:14]=raw/32.
    events[:,:,29:]=-1
    for j in range(3):events[:,j,29+j]=0
    x=ep.body(events,root)
    t=ep.project(ep.norm(x.reshape(-1,1024)),base['time_rows']).reshape(-1,4,24)
    times=ep.grid(t[:,:,:21]+t[:,:,base['add_row']],26)
    co=ep.quantize(ep.tc.coef(np.full_like(times,-64.),times),38)
    h=rs.cell.h
    gap=h.S-co[3]-co[4]
    need(np.max(np.abs(gap))<=1 and not co[1].any(),'ready')
    co[4]+=gap
    engine=h.CarryAssembly()
    trajectory=rs.ints.process(engine,co)
    status=trajectory[:,-1,:,0].astype(float)/h.Q
    y=ep.latent(x[:,-1],status,base)
    result=dict(cases=len(raw),symbols=raw.size,source_sha256=digest(raw),h_calls=engine.calls,
                q24_time_sha256=digest(q),state_sha256=digest(trajectory),profiles={})
    for name,record in sorted(profiles.items()):
        values=base.copy()
        values['source']=np.array(record['source'])
        values['bias']=np.tile(np.array(record['bias64'],dtype='<u4'),16).view('<f4')
        w=base['time_rows'].copy()
        for index,bits in record['time_deltas']:
            w.view('<u4').flat[index]=bits
        values['time_rows']=w
        need(np.array_equal(ep.quantize(w,24),q),'Q24 timing changed')
        for k,v in values.items():
            need(digest(v)==record['array_hashes'][k],'array digest')
        buf=io.BytesIO()
        np.savez_compressed(buf,**values)
        archive_match=sha256(buf.getvalue()).hexdigest()==record['sha256']
        other=ep.latent(x[:,-1],status,values)
        decoded=rs.cell.decode(other,values)
        need(decoded.shape==raw.shape and np.array_equal(decoded,raw),'terminal symbols')
        result['profiles'][name]=dict(archive_match=archive_match,
            different_raw_time=len(record['time_deltas']),different_q24_time=0,
            bias_peak=float(np.max(np.abs(values['bias'].astype(float)-base['bias']))),
            changed_output=int(np.count_nonzero(y!=other)),
            changed_predecoder_grid=int(np.count_nonzero(ep.quantize(y,24)!=ep.quantize(other,24))),
            peak_q28=int(np.max(np.abs(ep.quantize(y,28)-ep.quantize(other,28)))),
            symbol_errors=int(np.count_nonzero(decoded!=raw)))
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('profiles',type=Path)
    args=p.parse_args()
    data=main(args.root,json.loads(args.profiles.read_text()))
    print(json.dumps(data,indent=1,sort_keys=True))
