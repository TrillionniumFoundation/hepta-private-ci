"""Exact rational Bernstein enclosure for the fixed gate table, independent of test data."""
import argparse,hashlib,json,math,struct,zipfile
from fractions import Fraction as Q
from pathlib import Path
GIT="0a7028fdf245107cfdd68f5099a4792c19f55916"
SOURCE="c77e407162061c06a9a34c5822b8751ebb2a71b1a5ff2a584c60e6b6ec63e764"
PACKED="081fbe7e3837bb4da1e8ced230e74393e0f2201c459c2bf345e7594f41b30150"
N=4096
STRIDE=16
KEYS=['epsilon_scaled','risk_limit','risk_end','risk_tail_rate','call_distance_limit','diffusion_scale','call_end','call_tail_rate','risk_step','call_step']
def need(c,s):
    if not c:raise ValueError(s)
def digest(b):return hashlib.sha256(b).hexdigest()
def read_table(path):
    need(path.stat().st_size==253216 and not path.is_symlink(),"file")
    raw=path.read_bytes()
    need(digest(raw)==SOURCE and hashlib.sha1(b'blob 253216\0'+raw).hexdigest()==GIT,'identity')
    table={}
    with zipfile.ZipFile(path) as z:
        need(len(z.infolist())==16,'object count')
        for info in z.infolist():
            key=info.filename[:-4]
            width=4*N if key in ('risk_coeff','call_coeff') else 1
            need(info.file_size==128+8*width and info.filename==key+'.npy' and key not in table,'bytes')
            v=z.read(info)
            need(v.startswith(b'\x93NUMPY\x01\x00v\x00') and v[10:128].strip()==("{'descr': '<f8', 'fortran_order': False, 'shape': "+("(4, 4096)" if width>1 else "()")+", }").encode(),'typed array')
            arr=list(struct.unpack('<%df'%width,struct.pack('<%df'%width,*struct.unpack_from('<%dd'%width,v,128))))
            table[key]=arr if width>1 else arr[0]
    return table
def compress(t):
    a=[t[k]*(STRIDE if k.endswith('_step') else 1)for k in KEYS]
    for op in ['risk','call']:
        data=t[op+'_coeff']
        for j in [3,2]:
            a+=data[j*N:(j+1)*N:STRIDE]
    need(len(a)==1034,'shape')
    wire=struct.pack('<1034f',*map(float,a))
    need(digest(wire)==PACKED and list(map(Q,struct.unpack('<1034f',wire)))==list(map(Q,a)),'lossless fp32 transport')
    return wire
def eval_spline(y,z,d,e,t):
    # Derivative is with respect to normalized cell coordinate.
    val=y+(z-y)*t*t*(3-2*t)+t*(1-t)*((1-t)*d-t*e)
    deriv=6*(z-y)*t*(1-t)+(1-t)*(1-3*t)*d+t*(3*t-2)*e
    return val,deriv
def prove(tab,key):
    h=tab[key+'_step']
    coeff=tab[key+'_coeff']
    y=coeff[3*N:]+[tab[key+'_end']]
    if key=='risk':
        tail=-y[-1]*tab['risk_tail_rate']
        need(tab['risk_limit']-tab['epsilon_scaled']<=h*(N+1),'risk domain')
    else:
        scale=tab['diffusion_scale']
        dist=tab['call_distance_limit']
        tail=tab['call_tail_rate']*(1-y[-1])*(scale+dist)
        # exp(x) exceeds this finite positive Taylor sum on the positive axis.
        x=h*(N+1)
        need(x>0 and sum(x**k/math.factorial(k)for k in range(24))>1+dist/scale,'call domain')
    slopes=coeff[2*N:3*N]+[tail]
    worst=Q(0)
    worst_at=None
    def segment(i,step,u):
        return eval_spline(y[i],y[i+step],slopes[i]*h*step,slopes[i+step]*h*step,u)
    def difference(i,u):
        j=i//STRIDE*STRIDE
        a,b=segment(i,1,u)
        c,d=segment(j,STRIDE,(u+i-j)/STRIDE)
        return a-c,b-d/STRIDE
    for i in range(N):
        # The last segment extends one whole fine spacing beyond the grid to cover
        # any difference between quantized table spacing and the analytic cutoff.
        L=Q(2 if i==N-1 else 1)
        a,b=difference(i,Q(0))
        c,d=difference(i,L)
        ctl=[a,a+L*b/3,c-L*d/3,c]
        bound=max(map(abs,ctl))
        if bound>worst:worst,worst_at=bound,i
    factor=Q(1,2) if key=='risk' else Q(1)
    bound=worst*factor
    return dict(fine_intervals=N,coarse_intervals=N//STRIDE,largest_control_interval=worst_at,
                max_abs_gate_error_upper_ratio=[bound.numerator,bound.denominator],
                max_abs_gate_error_upper_float_rounded_up=math.nextafter(float(bound),math.inf))
def main(a):
    table=read_table(a.cache/GIT)
    wire=compress(table)
    rational={k:(list(map(Q,v)) if isinstance(v,list) else Q(v)) for k,v in table.items()}
    proof={key:prove(rational,key)for key in ['risk','call']}
    report=dict(original_git_blob=GIT,sha256=SOURCE,packed_sha256=PACKED,step=STRIDE,
                source_numeric_fp64=32782*8,reference_numeric_fp32=32782*4,
                retained_numeric_fp32=len(wire),ratio=32782*4/len(wire),
                scope='Real arithmetic on common FP32 knot data. Comparison is against the independent forward equations. Excludes evaluation rounding, training, non-tabulation errors and claims about sequence-level stability.',
                order=KEYS+['risk_y[256]','risk_slope[256]','call_y[256]','call_slope[256]'],
                gates=proof)
    if a.binary:
        with a.binary.open('xb')as f:f.write(wire)
    with a.out.open('x')as f:json.dump(report,f,indent=2);f.write('\n')
    print(json.dumps(report['gates']))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cache',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--binary',type=Path)
    main(p.parse_args())
