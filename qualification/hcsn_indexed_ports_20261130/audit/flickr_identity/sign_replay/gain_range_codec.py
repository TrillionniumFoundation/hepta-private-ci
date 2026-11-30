"""Full-contract finite-range wall quantization, including actual packed inter-process bytes."""
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np


HEAD=struct.Struct('>4sBBBI32s')
BITS=(4,6,8,12)


def port_model(root):
    sys.path.insert(0,str(root));sys.path.insert(0,str(root/'sign-replay-81306/physical-radial'))
    import paired
    from radial_wall import RadialBoundaryPort
    raw=(root/'price_table.json').read_bytes();table=json.loads(raw)
    return paired,RadialBoundaryPort(paired.Boundary(table),table),hashlib.sha256(raw).digest()


def financial_gain_bound(port):
    c=port.cell
    def extreme(tanh_limit):
        x=.38+.24*tanh_limit
        one=c.hit(c.z(x),1.)
        wall_log=.35*(one-.5)
        rel=1.38*np.exp(-wall_log)-1.
        return c.hit(c.z(rel)+c.z(.20),.92)
    lo,hi=extreme(1.),extreme(-1.)
    return float(hi-lo)


def limits(port,method):
    if method==0:return np.array([port.minimum,port.maximum])
    amplitude=financial_gain_bound(port)
    p=.5+.25*np.array([-amplitude,amplitude])
    return port.receiver_asset/(1+port.inverse(p))


def encode(values,low,high,bits):
    n=2**bits-1
    if np.min(values)<low-1e-12 or np.max(values)>high+1e-12:raise ValueError('contract-derived range exceeded')
    code=np.rint((values-low)*(n/(high-low))).clip(0,n).astype('u2').ravel()
    bitplanes=((code[:,None]>>np.arange(bits,dtype='u2'))&1).astype('u1')
    return np.packbits(bitplanes.ravel(),bitorder='little').tobytes(),len(np.unique(code))


def receive(root):
    source=sys.stdin.buffer
    hdr=source.read(HEAD.size);magic,method,bits,width,n,tablehash=HEAD.unpack(hdr)
    _,port,expected=port_model(root)
    if magic!=b'HGR2' or tablehash!=expected or method not in (0,1) or bits not in BITS or width!=4 or n!=6000:raise ValueError('layout')
    data=source.read()
    if len(data)!=n*32*bits//8:raise ValueError('incomplete packed walls')
    planes=np.unpackbits(np.frombuffer(data,dtype=np.uint8),bitorder='little').reshape(-1,bits)
    words=planes.astype('u2')@(2**np.arange(bits,dtype='u2'))
    lo,hi=limits(port,method)
    w=lo+words.astype('f8')*(hi-lo)/(2**bits-1)
    y=port.receive(w.reshape(n,32),width)
    out=io.BytesIO()
    np.save(out,y,allow_pickle=False)
    sys.stdout.buffer.write(out.getvalue())


def run(root,frames,captions,destination):
    src,p,tablehash=port_model(root)
    stage=root/'sign-replay-81306';work=stage/'physical-radial'
    sel=json.loads((work/'selection.json').read_text());held=json.loads((work/'test.json').read_text())
    seal=hashlib.sha256((work/'selection.json').read_bytes()).hexdigest();assert held['seal']==seal
    width=sel['choices']['finance']['selected_width'];scale=sel['choices']['finance']['selected_scale'];assert width==4 and scale==.5
    im=np.load(frames)['image'].reshape(8000,-1).astype('f8')
    text=src.lexical(root/'names.txt',captions)
    im,te,_=src.cca(im,text);cc=json.loads((stage/'system/coordinates.json').read_bytes());sign=np.array(cc['left_singular']['sign'])
    v=np.concatenate([src.center(im,6000)[7000:],src.center(te,30000)[35000:]])*sign
    y=p.activation(v,'finance',scale,width);walls=p.transmit(y,width)
    f=p.receive(walls,width);base_metrics,base=src.ranks(f[:1000],f[1000:]);assert abs(base_metrics['5']['mean']-held['results']['finance_float64']['metrics']['5']['mean'])<1e-12
    boot=np.random.default_rng(81306).integers(0,1000,size=(5000,1000))
    rows={};by={};amp=financial_gain_bound(p)
    for method in (0,1):
        lo,hi=limits(p,method);lo=float(lo);hi=float(hi)
        for bits in BITS:
            label=('tight' if method else 'original')+'_'+str(bits)
            buf,count=encode(walls,lo,hi,bits)
            header=HEAD.pack(b'HGR2',method,bits,width,len(y),tablehash)
            proc=subprocess.run([sys.executable,str(Path(__file__).resolve()),'recv',str(root)],
                               input=header+buf,capture_output=True,check=False,timeout=60)
            if proc.returncode:raise RuntimeError(proc.stderr.decode('utf-8','replace'))
            raw=proc.stdout
            decoded=np.load(io.BytesIO(raw),allow_pickle=False)
            metr,per=src.ranks(decoded[:1000],decoded[1000:]);by[label]=per
            quant=(hi-lo)/(2*(2**bits-1))
            # For negative drift |H_d| <= 2 phi((-d-mu*T)/sqrt(T))/sqrt(T), T=1.
            slope_bound=np.sqrt(2/np.pi)*p.receiver_asset/(.22*lo**2)
            exacterr=float(np.max(abs(decoded-f))/(4*np.sqrt(width)))
            assert exacterr<slope_bound*quant+1e-12
            delta=per[:,1]-base[:,1]
            rows[label]=dict(bits=bits,contract_range=[lo,hi],possible_codes=2**bits,observed_codes=count,exceeded_range=0,
                             payload_bytes=len(buf),header_bytes=HEAD.size,bytes_per_32_walls=32*bits//8,
                             payload_sha256=hashlib.sha256(buf).hexdigest(),expected_abs_hit_error_bound=slope_bound*quant,
                             actual_max_abs_hit_error=exacterr,mean_r5=metr['5']['mean'],directions=metr,
                             difference_vs_float=float(delta.mean()),paired_95_vs_float=np.quantile(delta[boot].mean(1),[.025,.975]).tolist())
    for bits in BITS:
        delta=by['tight_'+str(bits)][:,1]-by['original_'+str(bits)][:,1]
        rows['tight_'+str(bits)]['tight_minus_wide_at_same_bits']=dict(delta=float(delta.mean()),
            paired_95=np.quantile(delta[boot].mean(1),[.025,.975]).tolist())
    np.savez_compressed(destination.with_suffix('.npz'),reference=base,**by)
    o=dict(derived_full_contract_gain_limit=amp,full_R5=base_metrics['5']['mean'],exposures=192000,selection_sha256=seal,
           nominal_price_table_sha256=tablehash.hex(),per_image_sha256=hashlib.sha256(destination.with_suffix('.npz').read_bytes()).hexdigest(),
           all_inputs_observed_range=[float(walls.min()),float(walls.max())],rows=rows)
    with destination.open('x') as fh:json.dump(o,fh,sort_keys=True,indent=2);fh.write('\n')
    print(json.dumps({k:v['mean_r5'] for k,v in rows.items()}))


if __name__=='__main__':
    if sys.argv[1]=='recv':receive(Path(sys.argv[2]))
    else:run(*(Path(x) for x in sys.argv[2:]))
