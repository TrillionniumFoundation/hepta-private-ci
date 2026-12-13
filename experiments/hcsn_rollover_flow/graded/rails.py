r"""双单元 120 拍报价传导。复算命令为 python -B -m graded.rails。

每站两个已精确静息的隐式单元，首拍给其中一个 p∈[-.51,-.49]，另一
个给 0，随后零驱动。各只读一次第 120 拍的 s=log1p(y)。令 F(p) 为
有脉冲一路的无噪读数，另一路无噪恒为 0。两路可分别叠加与 p 无关
的测量误差，幅度至多 η。权重由两读数差在 [-.02,.02] 上作三次平滑
阶跃，范围外恒为 0 或 1。因 F(p)>.042，合法读数恰好选中有脉冲
一路，另一路导数为零。外部固定的换位位可交换两路。这个 C¹ 接收器
不接收上游的类别标签。

对选出的 x，令 A*=.04235048770716011，下一站脉冲为
p⁺=F⁻¹[A*+g(x−A*)]+β。β 是加在选出的一路上的固定偏差，绝对值
至多 4e−11。另一脉冲严格为零。逆函数按端点切线作有界 C¹ 延拓，
合法链不会用到延拓部分。实数模型中采用精确反函数。成本包含两个
神经元和反解，不能据此声称已有硬件速度或能耗优势。

证明将脉冲区间分成八个闭段，每步对隐式标量方程求两次导数。若
j=S′，则 S″=[s″+μh″−(A C″+μ r″)j²]/D，D=1+A C′+μr′。
先用已有切向包围算 j² 区间，再分别给 C″j²、r″j² 加入成对生成向量。
以中心 D 替代真实分母时，若变化至多 δ，解的相对附加界为 δ/(D−δ)。
慢状态另加 ν·sup|r″|·中点半径·sup|S″| 的误差。所有舍入外包。
各片二阶导数由局部 Bernstein 系数界定。表在结点一阶连续且导数
Lipschitz，故只需几乎处处求二阶导数。横穿结点的参数是孤立点，若
j=0，二阶式中对应的曲率项消失。绝对连续性允许积分这些导数界。
每段 F″ 的下界为正，故 F′ 极值在端点；逐段验证
.001851<F′<.002185 及 |F″|/(F′)²<6700。

记 z=F(p)−A*，M=.002185，B=1.85e−5。B 盒严格在反函数值域内。
由 |z⁺|≤g|z|+gη+M|β| 的有限等比和，1024 步内都不离盒，
并给 β 留足余量。沿报价坐标 log(F′) 的导数幅度至多 6700。固定
噪声及换位位求导，令 q=6700[(g−1)B+gη]，单层脉冲偏导落在
[g(1−q),g/(1−q)]，利用了 exp(−q)≥1−q。取 g=1.00008，初始
|p+.5|≤.003，η=1e−8，全部脉冲坐标后缀偏导在 [1,1.175] 内。
只界定合法活动方向，不保证整个二维雅可比的最小奇异值。

导数保持不能保证不同噪声下的幅度可辨。零偏置时选两组相反的常量
测量误差，可使两端点在第 1024 站完全重合，误差幅度不到 6.02e−9。
若初始半宽改为 .0045 且 η≤8e−9，两个端点对任意允许误差仍分居
报价中心两侧。

更紧的同路由两幅值极限。设全高带在 F 坐标中的宽度为 W、中心为 m，
T=1+g+⋯+g^(N−1)。同一分支、β=0 且所有噪声下都留在高带时，每个
输入的可达输出恰是半径 gηT 的闭区间，故两幅值必可区分要求 W>4gηT。
η=1e−8 对任意 g≥1 均违反。反向取输入报价 A*+(m−A*±W/4)/g^N，
中间无噪报价在 A* 与目标四分位点间。在 g=1.00008、η=9.30e−9 下，
总偏差半径 (gη+M|β|)T<W/4，末端真实报价分居 m 两侧。若出口另加
一次同预算的读误差，改用 η=9.29e−9 仍可分辨。这里判别的是
同一路由上另加的一位，把路由本身计入时可承载四种组合。
数值测试以 β=0 的报价递推并行生成中间目标后，
对 8192 个脉冲分别求逆、重新运行原单元并检查读数残差。它只检验
耦合方程，未测试逐站累积浮点舍入的串行部署。
"""
from fractions import Fraction as Q
from math import floor, ceil
from pathlib import Path
import json
import sys
from graded.bound import tick, radius, propagate
from implicit import tube as T
from implicit.tube import A,MU,NU,SCALE
from implicit.certify import derivative, evaluate, grid


def split(lo,hi):
    return (lo+hi)/2,(hi-lo)/2


def product(pair,other):
    vals=[x*y for x in pair for y in other]
    return min(vals),max(vals)


def square(lo,hi):
    return (0 if lo<=0<=hi else min(lo*lo,hi*hi)),max(lo*lo,hi*hi)


def second_ranges(lo,hi):
    """Piecewise polynomial second derivatives, both sides included when needed."""
    values=[[],[]]
    first=floor((lo+Q('8.05'))*256)
    if grid(first)==lo:
        first-=1
    last=floor((hi+Q('8.05'))*256)
    assert 0<=first<=last<len(T.POLY)
    for i in range(first,last+1):
        a=max(Q(0),256*(lo-grid(i)))
        b=min(Q(1),256*(hi-grid(i)))
        assert a<=b
        for store,row in zip(values,T.POLY[i][2:]):
            # On [a,b], the second derivative is quadratic. Bound by its
            # three Bernstein coefficients after restriction to that subinterval.
            p=derivative(row)
            assert p[3]==0
            start=evaluate(p,a)
            store.extend((start,start+(b-a)*(p[1]+2*p[2]*a)/2,evaluate(p,b)))
    return [(min(x),max(x)) for x in values]


def tick2(cur,nxt,tangent,curvature,du):
    m=(cur[0]+nxt[0])/2
    r=(radius(cur[2])+radius(nxt[2]))/2
    C2,R2=second_ranges(m-r,m+r)
    lc,lr=max(map(abs,C2)),max(map(abs,R2))
    _,_,dc,dr=T.field(m)
    den=1+A*dc+MU*dr
    delta=(A*lc+MU*lr)*r
    assert den>delta
    p,q,v=tangent
    num=p+MU*q+A*du
    spread=radius(v,1,MU)
    jj=product((num-spread,num+spread),(1/(den+delta),1/(den-delta)))
    j2=square(*jj)
    a0,ar=split(*product(C2,j2))
    b0,br=split(*product(R2,j2))
    p,q,v=curvature
    # j''=[p''+mu q''−A C''(j')²−mu r''(j')²]/D.
    j=(p+MU*q-A*a0-MU*b0)/den
    size=abs(j)+(radius(v,1,MU)+A*ar+MU*br)/den
    ej=size*delta/(den-delta)
    ey=NU*lr*r*(size+ej)
    a,b,c=T.linear(2/den-1,2*MU/den)
    f,g,k=T.linear(NU*dr/den,1-NU+NU*dr*MU/den)
    w=[((a*x+b*y)//c,(f*x+g*y)//k) for x,y in v]
    for dx,dy in ((-A*ar/den,Q(0)),(-MU*br/den,NU*br),(ej,Q(0))):
        w.append((floor(2*dx*SCALE),floor((NU*dr*dx+dy)*SCALE)))
    p1,q1=2*j-p,(1-NU)*q+NU*(dr*j+b0)
    w.extend([(len(w)+1,0),(0,len(w)+1+ceil(ey*SCALE))])
    return Q(floor(p1*SCALE),SCALE),Q(floor(q1*SCALE),SCALE),w


def refine(c,h,delay=120):
    state=(Q(0),T.R0,[])
    v=(Q(0),Q(0),[])
    w=(Q(0),Q(0),[])
    for i in range(delay):
        new,nv=tick(state,v,c if i==0 else 0,int(i==0),h if i==0 else 0)
        w=tick2(state,new,v,w,int(i==0))
        state,v=new,nv
    return state[0],radius(state[2]),v[0],radius(v[2]),w[0],radius(w[2])


CENTER=Q('-.5')
SPAN=Q('.01')
REFERENCE=Q('.04235048770716011')
BAND=Q('.0000185')
SLOW=Q('.001851')
FAST=Q('.002185')
LIP=Q(6700)
EXTRA=Q('4e-11')
G=Q('1.00008')
DEPTH=1024


def out(x,lower=False):
    """Outward decimal to 18 places, as text to avoid a second rounding."""
    n=(floor if lower else ceil)(x*SCALE)
    return ('-' if n<0 else '')+f'{abs(n)//SCALE}.{abs(n)%SCALE:018d}'


def curve():
    T.certificate()
    T.smooth()
    half=SPAN/8
    nodes=[propagate(CENTER-SPAN+2*j*half,Q(0),120) for j in range(9)]
    rows=[]
    for i in range(8):
        p=CENTER-SPAN+(2*i+1)*half
        _,_,v,w,c,r=refine(p,half)
        # C^1 with Lipschitz first derivative. Positive a.e. curvature
        # puts the extrema of the derivative at the two endpoints.
        assert v>w and c-r>0
        lo=nodes[i][2]-nodes[i][3]
        hi=nodes[i+1][2]+nodes[i+1][3]
        assert SLOW<lo<=hi<FAST
        lip=(c+r)/lo**2
        assert lip<LIP
        rows.append(dict(left=str(p-half),right=str(p+half),
                         slope_lo=out(lo,True),slope_hi=out(hi),
                         curvature_lo=out(c-r,True),curvature_hi=out(c+r),
                         log_derivative_lipschitz=out(lip)))
    anchor_error=abs(nodes[4][0]-REFERENCE)+nodes[4][1]
    assert anchor_error<Q('1e-13')
    left,right=nodes[0],nodes[-1]
    assert left[0]+left[1]<REFERENCE-BAND<REFERENCE+BAND<right[0]-right[1]
    assert left[0]-left[1]-2*Q('1e-8')>Q('.02')
    assert SLOW*SPAN-Q('1e-13')>BAND
    return rows


def criterion(amplitude,noise,g):
    # The increase of F was proved first. Actual input intervals can
    # therefore be initialized with two point evaluations.
    x=[];minimum=[]
    for sign in (-1,1):
        s,r,_,_=propagate(CENTER+sign*amplitude,Q(0),120)
        assert sign*(s-REFERENCE)>r
        x.append(abs(s-REFERENCE)+r)
        minimum.append(abs(s-REFERENCE)-r)
    initial=max(x)
    assert 1<=g<=G
    drift=g*noise+FAST*EXTRA
    factor=g**DEPTH
    total=Q(DEPTH) if g==1 else (factor-1)/(g-1)
    final=factor*initial+drift*total
    assert final<BAND
    # q is an upper bound on the change of log F' between p and the
    # implicit inverse BEFORE the additive pulse bias.
    q=LIP*((g-1)*BAND+g*noise)
    assert 0<q<1
    local_min=g*(1-q)
    local_max=g/(1-q)
    lo=min(Q(1),local_min**DEPTH)
    hi=max(Q(1),local_max**DEPTH)
    assert lo>Q('.933') and hi<Q('1.175')
    if g==G:
        assert local_min>1
    # Analog distinguishability is a separate question from derivatives.
    if amplitude==Q('.003'):
        # Pick opposite constant measurement errors and zero bias to merge
        # the two endpoint signals at depth N. Inputs have identical rail bits.
        cancellation=(x[0]+x[1])*factor/(2*g*total)
        assert cancellation<noise
        separation=dict(collision_noise_upper=out(cancellation))
    else:
        # Endpoints keep opposite signs for every admissible noise/bias.
        gap=factor*min(minimum)-drift*total
        assert gap>Q('4e-7')
        separation=dict(endpoint_sign_margin=out(gap,True))
    return dict(gain=str(g),input_half_width=str(amplitude),measurement_error=str(noise),
                initial_read_radius=out(initial),final_read_radius=out(final),
                log_slope_change=out(q),step_floor=out(local_min,True),
                step_ceiling=out(local_max),suffix_floor=out(lo,True),
                suffix_ceiling=out(hi),**separation)


def capacity():
    # Sharp threshold for a pair of amplitudes sharing the same bit route
    # when beta=0. This argument is specific to this unsaturated affine
    # recurrence in F coordinates, not a limitation of arbitrary relays.
    left,dl,_,_=propagate(CENTER-SPAN,Q(0),120)
    right,dr,_,_=propagate(CENTER+SPAN,Q(0),120)
    min_width=right-left-dl-dr
    max_width=right-left+dl+dr
    assert max_width<4*DEPTH*Q('1e-8')
    # The reference must lie in the inner half of F's image.
    assert abs((left+right)/2-REFERENCE)+(dl+dr)/2<min_width/4
    assert max(abs(left-REFERENCE)+dl,abs(right-REFERENCE)+dr)<Q('21e-6')
    factor=G**DEPTH
    total=(factor-1)/(G-1)
    eps=Q('9.30e-9')
    gap=min_width/4-(G*eps+FAST*EXTRA)*total
    assert gap>Q('8.19e-9')
    # Optionally read the final pulse through one more independently noisy F.
    terminal_eps=Q('9.29e-9')
    assert min_width/4-(G*terminal_eps+FAST*EXTRA)*total-terminal_eps>Q('9.5e-9')
    q=LIP*((G-1)*Q('21e-6')+G*eps)
    assert G*(1-q)>1 and (G/(1-q))**DEPTH<Q('1.175')
    return dict(max_width=out(max_width),min_width=out(min_width,True),
                unbiased_critical_lo=out(min_width/(4*G*total),True),
                unbiased_critical_hi=out(max_width/(4*G*total)),
                guaranteed_noise=str(eps),midpoint_margin=out(gap,True),
                suffix_ceiling=out((G/(1-q))**DEPTH),suffix_floor='1')


def proof():
    if not __debug__:
        raise RuntimeError('Run without -O to enable all assertions')
    rows=curve()
    configs=[criterion(a,e,g) for a,e in [(Q('.003'),Q('1e-8')),(Q('.0045'),Q('8e-9'))]
             for g in (Q(1),G)]
    return dict(delay=120,depth=DEPTH,active_pulse_band=['-0.51','-0.49'],
                idle_pulse=0,reference=str(REFERENCE),pulse_bias=str(EXTRA),
                strips=rows,chains=configs,same_route_pair=capacity())


def late(p):
    """Numerical implicit flow and derivative of the active rail."""
    import numpy as np
    from implicit.cell import step,channels,R0
    s=np.zeros_like(p,dtype=float)
    h=np.full_like(s,R0)
    ds,dh=np.zeros_like(s),np.zeros_like(s)
    for i in range(120):
        y,k=step(s,h,p if i==0 else 0.,.45,1.)
        _,_,dc,dr=channels((s+y)*.5)
        j=(ds+float(MU)*dh+(.225 if i==0 else 0.))/(1+.225*dc+float(MU)*dr)
        ds,dh=2*j-ds,(1-float(NU))*dh+float(NU)*dr*j
        s,h=y,k
    return np.log1p(np.expm1(s)),ds


def inverse(x):
    """Actual scalar inverse by Newton, C1 rational extension outside the image."""
    import numpy as np
    x=np.asarray(x,dtype=float)
    p0,p1=-.51,-.49
    (a,b),(d,e)=late(np.array([p0,p1]))
    z=np.clip(x,a,b)
    p=p0+(p1-p0)*(z-a)/(b-a)
    for _ in range(8):
        s,slope=late(p)
        if np.max(abs(s-z))<2.e-14:
            break
        p=np.clip(p+(z-s)/slope,p0,p1)
    else:
        raise ArithmeticError('inverse residual too large')
    # Equal endpoint derivatives and bounded tails.
    l,r=(x-a)/d,(x-b)/e
    return np.where(x<a,p0+l/(1+abs(l)/.005),
                    np.where(x>b,p1+r/(1+abs(r)/.005),p))


def receive(first,second,flip,gain=1.,bias=0.):
    """Two noisy log quotes in, two pulse commands out. No input bit label."""
    import numpy as np
    r=np.clip((first-second+.02)/.04,0.,1.)
    w=r*r*(3-2*r)
    x=w*first+(1-w)*second
    y=inverse(float(REFERENCE)+gain*(x-float(REFERENCE)))+bias
    a=np.where(flip,1-w,w)
    return y*a,y*(1-a)


def check():
    """Evaluate 1024 coupled inverse constraints in a batch for the zero-bias case."""
    import numpy as np
    rng=np.random.default_rng(59172)
    start=np.array([-.503,-.497,-.503,-.497,-.501,-.499,-.5,-.5])
    g=float(G)
    n=len(start)
    bits=rng.integers(0,2,(DEPTH,n),dtype=np.int8)
    bits[:,1]=bits[:,0]
    label=np.vstack([np.zeros(n,dtype=np.int8),np.bitwise_xor.accumulate(bits,axis=0)])
    z=np.zeros((DEPTH+1,n))
    z[0],d0=late(start)
    denom=g*(g**DEPTH-1)/(g-1)
    collision=(z[0,1]-z[0,0])*g**DEPTH/(2*denom)
    noise=rng.choice([-1.e-8,1.e-8],(DEPTH,n))
    noise[:,:4]=[collision,-collision,-1.e-8,1.e-8]
    assert 0<collision<1.e-8
    for i in range(DEPTH):
        z[i+1]=float(REFERENCE)+g*(z[i]+noise[i]-float(REFERENCE))
    inactive=rng.choice([-1.e-8,1.e-8],(DEPTH,n))
    active=z[:-1]+noise
    x=np.where(label[:-1],inactive,active)
    y=np.where(label[:-1],active,inactive)
    u,v=receive(x,y,bits,g)
    assert np.all(np.where(label[1:],u,v)==0.)
    pulse=u+v
    assert np.max(abs(pulse+.5))<.01
    realized,ds=late(pulse)
    residual=float(np.max(abs(realized-z[1:])))
    assert residual<2.e-14
    slopes=np.vstack([d0,ds])
    gains=g*slopes[:-1]/slopes[1:]
    suffix=np.cumprod(gains[::-1],axis=0)
    assert 1.<suffix.min()<=suffix.max()<1.175
    separation=float(abs(pulse[-1,0]-pulse[-1,1]))
    assert separation<1.e-9
    return dict(chains=n,depth=DEPTH,active_commands=n*DEPTH,rail_errors=0,
                min_suffix=float(suffix.min()),max_suffix=float(suffix.max()),
                max_abs_pulse_offset=float(np.max(abs(pulse+.5))),
                max_read_residual=residual,collision_noise=float(collision),
                collision_endpoint_distance=separation)


if __name__=='__main__':
    record=dict(exact=proof(),sample=check())
    target=Path(__file__).with_suffix('.json')
    if '--write' in sys.argv:
        target.write_text(json.dumps(record,indent=2)+'\n')
    saved=json.loads(target.read_text())
    assert saved['exact']==record['exact']
    for name,x in record['sample'].items():
        tol=1.e-9 if isinstance(x,float) else 0
        assert abs(saved['sample'][name]-x)<=tol
    print(json.dumps(record['exact']['chains'],indent=2))
    print(json.dumps(record['sample'],sort_keys=True))
    print(json.dumps(record['exact']['same_route_pair'],sort_keys=True))
