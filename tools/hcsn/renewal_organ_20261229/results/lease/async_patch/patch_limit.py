"""Full F64 Markov collision proofs. The scalar tail compression is exact."""
from dataclasses import replace
from hashlib import sha256
import numpy as np
from patch_hia import BANDS
from async_native import coordinates
from async_limit import ab,same,bits,real
from async_bound import need

def barriers(h):
    # All comparisons on native v8 result bit patterns. Positive values are ordered.
    def f(i,x):
        d,r=h.fixed[i]
        y=h.ready(x,bits(d),bits(r))
        need(y==bits(real(x)*d+r),'A63 round')
        return y
    low,high=bits(.47),bits(.9)
    L,H=bits(float.fromhex('0x1.700ad3d7ace74p-1')),BANDS[0]
    for i in range(3):need(f(i,low)>=low and f(i,high)<=high,'slot invariant')
    need(L<H and f(2,L)==L and f(2,H)==H,'idle basins')
    y=f(0,low)
    need(f(2,y)>=y and f(0,y)>=H and f(1,high)<=L,'00 vs 1')
    marks={}
    for i in range(2):
        l,u=f(i,L),f(i,H)
        need(l<u==BANDS[i+1],'pulse split')
        marks[str(i)]=[real(l).hex(),real(u).hex()]
    return dict(lo_fixed=real(L).hex(),hi_fixed=real(H).hex(),
        minimum_00_before_idles=real(f(0,y)),maximum_1_before_idles=real(f(1,high)),
        gap_image_hex=marks,calls=6+2+1+3+4)

def modes(m,h,states):
    # Same plateau for all branches, common clock. Actual min and max trajectories
    # of each scalar map merge iff the corresponding mode of every branch merges.
    p=np.exp(-m.rates*1.5)
    q=-np.expm1(-m.rates*1.5)
    bank=np.stack([s.memory for s in states])
    out=np.empty_like(bank[0])
    times=np.zeros_like(out,dtype=int)
    calls=0
    for k,j in np.ndindex(out.shape):
        x,y=bits(min(bank[:,k,j])),bits(max(bank[:,k,j]))
        u=bits(float(states[0].boundary[-1,k]))
        d,g=bits(p[j]),bits(q[j])
        bias=real(g)*real(u)
        def step(a):
            nonlocal calls
            calls+=1
            v=h.boundary(a,u,d,g,0)
            need(v==bits(real(d)*real(a)+bias),'native F64')
            return v
        while x!=y and times[k,j]<160000:
            x,y=step(x),step(y)
            times[k,j]+=1
        need(x==y,'stationary merge')
        out[k,j]=real(x)
    n=int(times.max())
    need(n>0,'nontrivial theta')
    for k,j in np.ndindex(out.shape):
        x=bits(out[k,j])
        u=bits(float(states[0].boundary[-1,k]))
        d,g=bits(p[j]),bits(q[j])
        for _ in range(n-int(times[k,j])):
            y=h.boundary(x,u,d,g,0);calls+=1
            if y==x:break
            x=y
        out[k,j]=real(x)
    out.flags.writeable=False
    def rebuild(s):
        x=replace(s,memory=out,cursor=s.cursor+n,physical_time=s.physical_time+1.5*n)
        m.validate_state(x)
        return x
    common=list(map(rebuild,states))
    need(all(same(x,common[0])for x in common),'complete state')
    return common[0],n,times.tolist(),calls
def collision(m,h,ports,initials,warm):
    step,undo,tri=ports
    states=[m.initial()for _ in initials]
    y=[0]*len(states);z=[2]*len(states)
    valid=[0]*len(states)
    expected=[0]*len(states)
    triple=[None]*len(states)
    first=None;allab=None
    for t in range(1,1001):
        for j,w in enumerate(initials):
            digit=int(w[t-1]) if t<=len(w) and w[t-1]!='2' else None
            _,s,_=h.pulse(m,states[j],digit,1.5)
            states[j]=s
            x=coordinates(s)
            # The decoder runs solely on the post-step observations and its own live code.
            new,log=step(x,y[j])
            need(undo(x,new,log)==y[j],'undo baseline')
            y[j]=new;z[j],triple[j]=tri(x,z[j])
            if digit is not None:
                expected[j]=digit+2*(expected[j]&1)
                valid[j]+=1
            need(y[j]==expected[j] and (valid[j]<2 or triple[j]==expected[j]),'online prefix')
        if t>=max(map(len,initials)) and len(set(map(ab,states)))==1:
            if first is None:first=t
            if ab(states[0])==allab:break
            allab=ab(states[0])
    else:raise ArithmeticError('common plateau absent')
    need(y==list(range(int(warm),4)) and (not warm or len(set(z))==3),'suffix witnesses')
    x=coordinates(states[0])
    s,n,times,calls=modes(m,h,states)
    # No A/B changes. Run the HIA-v9 patch on every observation during the compressed theta tail.
    for j,code in enumerate(y):
        reply=code
        for _ in range(n):
            reply,l=step(x,reply)
            need(reply==code and l==0,'hold')
        need(tri(x,z[j])==(z[j],triple[j]),'tri hold')
    # Test the lost-bit lower bound after appending the same pulse.
    _,post,_=h.pulse(m,s,1,1.5)
    xx=coordinates(post)
    transitions=[step(xx,code)for code in y]
    need(len(set(transitions))==len(y) and len(set(a for a,l in transitions))==2,'lost bit')
    for old,(current,token) in zip(y,transitions):
        need(undo(xx,current,token)==old and undo(xx,current,1-token)==(old^2),'undo token')
    need(s.cursor==n+t and s.physical_time==1.5*s.cursor,'clock')
    return dict(heads=initials,padded_with_idle_to_tick=s.cursor,elapsed=1.5,
       first_AB_equal_common_tail_tick=first,stationary_proved_tick=t,compressed_ticks=n,
       mode_meet_ticks=times,extra_v8_mode_calls=calls,tail_step_calls=n*len(states),
       full_state_equal=True,time=s.physical_time,core=s.core_id,
       ABtheta_sha256=sha256(ab(s)+s.memory.tobytes()).hexdigest(),
       expected=expected,live=y,ternary_codes=z if warm else None,
       after_common_one_and_undo_tokens=transitions)
