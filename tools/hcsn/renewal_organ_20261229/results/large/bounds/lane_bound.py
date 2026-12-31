"""Quick scalar and DCT audit. Never allocates a full model or loads the application truth table."""
from pathlib import Path
import ast,sys,hashlib,json,math,warnings,gc
from types import SimpleNamespace
import numpy as np
PINS={'large_lanes.py':'f6d5f4e7d4896cca2b7bd728a49193b55799c98639322b26f7e880b92cac630b',
      'large_ram.py':'ad145b8ac0f453c1ba37ac9fa70099edf9c858777632496151caf77145af9baa',
      'large_build.py':'25f9a498aaa09152c398775c76eca19cde4f3260cf0d00f03bcf46c6ad1381a5'}
COMPILER='5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081'
KERNEL='9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b'
ETA=2e-8
DOT=2e-12
N=512

def check(x,msg='certificate'):
    if not x:raise ArithmeticError(msg)

def pinned(path,pin):
    raw=Path(path).read_bytes()
    check(hashlib.sha256(raw).hexdigest()==pin,'source changed')
    return raw

def setup(root):
    global compiler,core,op
    root=Path(root).resolve()
    sources={n:pinned(root/n,k)for n,k in PINS.items()}
    sys.path.insert(0,str(root.parent))
    from hcsn.direct_stem_20261227 import program as compiler
    from hcsn.leased_stem_20261230 import model as core
    pinned(compiler.__file__,COMPILER)
    pinned(core.__file__,KERNEL)
    # Copy only pure matrix functions from the pinned source, omitting all application imports.
    wanted={'bits','slot','matrix','head','dct_program','prefix','overwrite','specialize','restore','inputs','audit'}
    constants={'WIDTH','COUNT','OFFSET','SIGNAL','REF','ALL','AMP','GAIN','ROWS'}
    nodes=[]
    for node in ast.parse(sources['large_lanes.py']).body:
        if isinstance(node,ast.FunctionDef)and node.name in wanted:nodes.append(node)
        if isinstance(node,ast.Assign)and len(node.targets)==1 and getattr(node.targets[0],'id',None)in constants:
            nodes.append(node)
    env=dict(np=np,math=math,FAMILIES=compiler.FAMILIES,check=check)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'<locked-matrix-functions>','exec'),env)
    op=SimpleNamespace(**env)
    check(len(set(op.ROWS))==16 and op.WIDTH==9 and op.REF==516 and op.GAIN==1024 and op.AMP==2048)

def norm(x):
    return float(np.linalg.norm(x))

def gram(C):
    d=len(C)
    check(float(np.max(abs(C)))<1.415/math.sqrt(d))
    worst=0.
    for i in range(0,d,96):
        G=C[:,i:i+96].T@C
        j=np.arange(len(G));G[j,i+j]-=1
        worst=max(worst,float(np.max(np.abs(G).sum(1))))
    upper=worst*1.0000001+2.1*d*DOT+1e-13
    check(upper<ETA)
    return dict(row_error=worst,certified_by=upper)

def old_heads(C):
    return {f'heads.{family}.{part}':(
       (8/math.sqrt(len(C))*(compiler.probe_matrix(family)@C[:,:32].T)).astype('f4')
       if part=='weight'else np.zeros(4,'f4'))
       for family in compiler.FAMILIES for part in ('weight','bias')}

def partial(p):
    d=p.config.width
    k=op.prefix(p)
    w=old_heads(p.basis)
    for site in ('drive','time','gate'):
        w[k+site+'.weight']=np.zeros((517,d),'f4')
        w[k+site+'.bias']=np.zeros(517,'f4')
    w[k+'out.weight']=(.001*p.basis[:517].T).astype('f4',order='C')
    return w

def check_specialization(p,w):
    # Keep the exact 16 head locations but use only independent fabricated signs.
    rng=np.random.default_rng(1957)
    t=rng.choice([-1,1],size=(512,16))
    U=op.dct_program(p)
    peak=0.
    for table in (t,-t,np.ones((512,16))):
        op.specialize(p,w,table)
        W,b=op.matrix(w)
        err=W[list(op.ROWS)]-table.T@U.T/2048
        peak=max(peak,float(np.linalg.norm(err,axis=1).max()))
        check(np.max(abs(b))==0)
    check(peak<8e-8*math.sqrt(N)/2048)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        op.specialize(p,w,1j*np.ones((512,16)))
    W,_=op.matrix(w)
    check(not np.any(W[list(op.ROWS)]),'complex-cast witness')
    return peak

def numerical(d,L,t):
    rootd=math.sqrt(d)
    a=math.sqrt(1+ETA)
    H=.375*rootd
    # C0 input, baseline residual, and pre-last normalized input error.
    prefix=H*2e-7+.00101*.81*(L-1)*math.sqrt(d/L)+L*1e-9
    delta=prefix/H
    lower=math.sqrt(1-ETA)
    rho=ETA+delta/math.sqrt(lower*(lower-delta))+32e-6/(9*(lower-delta)**2)+1e-9
    gain=1024
    drift=gain*(a*rho+ETA)+.001
    on=.825-.1*gain+.5*gain*(ETA+64e-6/(9*(lower-delta)**2)+1e-9+rho*rho)+.001
    off=.825+gain*(.9-7/9)-drift
    check(on<-101 and off>112)
    decay=.47236656
    peak=.4583333333333333
    # Arbitrary prefix, injected after a legal restore. Standard start has t=None.
    check((.60653065-.22313017)*(1-decay**2)>decay-.22313015)
    peakfloor=peak*(1-2*decay)+.06230909*.33765358/(1-.47236655)
    peakfloor-=2/3*.06230911*(decay-.60653065+.22313017)+1e-9
    warm=0. if t is None else 640*decay**t+.233*.60653066**t
    dz=warm+1024*3e-13
    check((1-decay)*peak>dz+1e-9,'positive selected lane')
    gap=peakfloor-dz-1e-10
    # Absolute residual and quantization allowances.
    resid=prefix+.00101*(.81*rootd+1.875*math.sqrt(513))/math.sqrt(L)
    injection=1.875*.067+3*.00013*(peak+dz)+1e-7
    post=resid+injection+2e-5
    radius=H*a+post+3*2048*a*(peak+dz)
    wt=math.sqrt(512)/2048
    base=wt*(a*post+H*ETA)
    gram_error=3*math.sqrt(512)*ETA*(peak+dz)
    extra=wt*(8e-8+2*DOT)*radius
    score=3*gap-base-gram_error-extra-1e-8
    return dict(prefix=prefix,rho=rho,match_upper=on,other_lower=off,state_l1_error=dz,ideal_history_floor=peakfloor,total_leak=3*gap-score,
       gap_lower=gap,residual_pre_cast=resid,residual_injection=injection,score_leakage=base,
       gram_leakage=gram_error,readout_leakage=extra,signed_lower=score)

def hot_failed():
    # An arbitrary old box state, not a state reached from the clean start.
    B=np.zeros(513);A=np.zeros(513)
    A[512]=B[512]=1.
    for j in range(12):
        drive=np.full(513,112.)
        drive[j]=-101.
        q=core.affine_coefficients(drive,np.full(513,64.),.05,1.)
        B,A=q['db']*B+q['g']*A+q['rb'],q['da']*A+q['ra']
    z=B[-1]-B[:-1]
    t=-np.ones(N);t[11]=1.
    bad=float(z@t)
    check(z.min()>.00015 and bad<-.0134)
    return dict(first_address=0,last_address=j,rows=513,smallest_z=float(z.min()),
                abs_sum=float(abs(z).sum()),gap=bad)

def probe_old(p,w,baseline,rho):
    # First all-negative nine-bit input. Earlier history may perturb normalized DCT input
    # by rho*sqrt(D). Only the changed 513 rows and a common unmodified head are needed.
    C=p.basis
    cfg=p.config;d=cfg.width;j=cfg.layers-1
    region=np.arange(4,517)
    r=region[:,None];k=np.arange(d)[None,:]
    sel=18 if d!=1024 else 2
    check(sel not in op.ROWS)
    ideal=C[:,:9]@(-np.ones(9))*math.sqrt(d)/3
    def projection(rows,cols,g):
        return (g*C[rows%d,cols%d]).astype('f4').astype(float)@ideal
    drive=projection(r+17*j+1,k+31*j+3,.25)+(.25*np.sin(2*math.pi*(region+.5+13*j)/d)).astype('f4')
    loc=(((region+37*j)%d)+.5)/d
    duration=np.exp(math.log(.075)+math.log(.9/.075)*loc)
    prob=(duration-cfg.dt_min)/(cfg.dt_max-cfg.dt_min)
    time=projection(r+29*j+5,d-1-k+11*j,.125)+np.log(prob/(1-prob)).astype('f4')
    gate=projection(r+37*j+7,k+23*j+9,.125)+(-2+.5*np.cos(2*math.pi*(region+17*j)/d)).astype('f4')
    gate_upper=float(max(gate)+.126*rho*math.sqrt(d)+1e-7)
    check(gate_upper<-.84)
    q=core.affine_coefficients(drive,time,.05,1.)
    m0=6*(.5*q['db']+.5*q['g']+q['rb']-.375)/(1+np.exp(-gate))
    q1=core.affine_coefficients(np.array([-85.]+[100.]*512),np.full(513,64.),.05,1.)
    m1=3*(.5*q1['db']+.5*q1['g']+q1['rb']-.375)
    h=op.matrix(w)[0][sel]
    scale=cfg.effective_residual_scale
    old=scale*(h@baseline)
    new=scale*(h@w[op.prefix(p)+'out.weight'][:,op.ALL].astype(float))
    approx=float(new@m1-old@m0)
    change=(norm(old)+1e-10)*(.49*rho*math.sqrt(d)+1e-7)
    rounding=4e-5*(norm(h)+1e-8)+2e-8
    lo=approx-change-rounding
    check(lo>0,'old drift inconclusive')
    return dict(row=sel,gate_upper=gate_upper,center=approx,lipschitz=change,
                rounded_error=rounding,old_readout_change_lower=lo)

def run_one(size):
    c=compiler.config_for(size);d=c.width;L=c.layers
    check((d,L)in ((1024,24),(2048,30),(2560,38)))
    check(c.initial_boundary==c.initial_ready==.5 and c.rms_eps==1e-6 and
          c.dt_min==.05 and c.dt_max==1. and abs(c.effective_residual_scale*math.sqrt(L)-1)<1e-14)
    p=SimpleNamespace(config=c,basis=compiler.dct_basis(d))
    C=p.basis
    spectrum=gram(C)
    w=partial(p);k=op.prefix(p)
    undo=op.overwrite(p,w)
    base=undo[k+'out.weight'][:,op.ALL].astype(float)
    U=op.dct_program(p)
    E=c.effective_residual_scale*(w[k+'out.weight'][:,op.ALL].astype(float)-base)
    E[:,:N]+=2048*U
    E[:,N]-=2048*U.sum(1)
    norms=np.linalg.norm(E,axis=0)
    check(norms[:N].max()+1e-7<.00013 and norms[N]+1e-5<.003 and norm(E.sum(1))+1e-5<.067)
    weights=w[k+'drive.weight'][op.SIGNAL].astype(float)
    code=op.bits(np.arange(512))
    line_err=float(np.linalg.norm(weights+(1024/(3*math.sqrt(d)))*(code@C[:,:9].T),axis=1).max()*math.sqrt(d))
    bias_err=abs(float(w[k+'drive.bias'][4])-(.825+1024*.9))
    check(line_err+bias_err<.0002)
    x=C[:,:9]*math.sqrt(d)/8
    projerr=norm(x.astype('f4').astype(float)-x)*8/math.sqrt(d)
    check(projerr+1e-9<2e-7)
    typical=numerical(d,L,None)
    warm=numerical(d,L,13)
    counter=hot_failed()
    fail=3*counter['gap']+numerical(d,L,12)['total_leak']+1e-7
    check(fail<-.035)
    counter['signed_upper']=fail
    for v in (typical,warm):
        check(v['gap_lower']>.02 and v['signed_lower']>.05)
    read=probe_old(p,w,base,typical['rho'])
    spec=check_specialization(p,w)
    op.restore(w,undo)
    check(all(np.array_equal(w[k],v)for k,v in undo.items()))
    return dict(size=size,D=d,L=L,gram=spectrum,signal_e_max=float(norms[:N].max()),
        reference_e=float(norms[N]),sum_e=norm(E.sum(1)),drive_cast=line_err,bias_cast=bias_err,
        projection_relative=projerr,readout_cast_subset=spec,standard=typical,warm13=warm,warm12_counter=counter,
        old_readout=read,complex_witness=True,partial_undo=True)

def main(root,out):
    setup(root)
    tables=[]
    for size in ('0.1B','0.5B','1B'):
        row=run_one(size)
        tables.append(row)
        print(size,row,flush=True)
        gc.collect()
    y=.825+.251*math.sqrt(2560)+.251
    hit=(.625+.5*y)*math.exp(-2*y)
    margin=(1-math.exp(-.025))*hit/(.5+hit)
    check(margin>1e-13 and np.exp(-.5)-np.expm1(-.5)==1.)
    result=dict(compiler=COMPILER,kernel=KERNEL,sources=PINS,gram_allowance=ETA,fp64_dot=DOT,
                ready_min_slack=margin,profiles=tables)
    out=Path(out)
    out.mkdir(exist_ok=True)
    data=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    (out/'lane_report.json').write_bytes(data)
    print(len(data),hashlib.sha256(data).hexdigest())

if __name__=='__main__':main(*sys.argv[1:])
