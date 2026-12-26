# Inequalities below hold in real arithmetic with binary32 inputs treated as exact.
def bounds():
 dtype=torch.float64
 head=w['act_head.0.weight'].double();bd=w['act_head.0.bias'].double()
 assert head.shape[1]==772
 row=w['act_head.2.weight'].double()
 out=w['act_head.2.bias'].double()
 raw=g[4].double()
 x0=F.linear(raw,head[:,:768],bd)+head[:,771][None]*7/255
 # Top probability, top-two gap and normalized entropy all in [0,1].
 c=x0+head[:,768:771].sum(1)*.5
 radius=.5*head[:,768:771].abs().sum(1)
 rad=1.129*radius
 f=F.gelu(c)
 d=torch.tensor(np.array([np.subtract(*get(q,p2))for q in pool]))
 width=f.shape[1]
 delta=F.pad(d,(0,width-64))
 W=row[0]-row[1]+delta;bias=out[0]-out[1]
 logit=f@W.T+bias; r=rad@W.abs().T
 lo=logit-r;hi=logit+r
 sign=(g[6][:,0]-g[6][:,1]).sign().double()
 worst=sign[:,None]*logit-r
 n=(f[:,:64].abs()+rad[:64]).norm(dim=1)
 minradius=worst.min(1).values/(2**.5*n)
 mid=f@W[-1]+bias
 fixed=mid.abs()/(2**.5*f[:,:64].norm(dim=1))
 # Exact PRICE hull preserving a known winner when combining *effective* matrices
 # for each of the two layers separately. Reference input S, H frozen at latest.
 base=w['scorer.3.weight'].double().flatten()
 rows=torch.tensor(np.array([get(q,p3)[0] for q in pool]))+base
 r1=torch.tensor(np.array([get(q,p1) for q in pool]))
 def hull(z,s,h,latest):
  dev=torch.einsum('nki,jli->jnkl',z.double(),r1-r1[-1]).abs().amax(0)
  diff=1.129*dev+(F.gelu(s.double())-h[...,:4].double()).abs()
  idx=latest.argmax(1)
  zh=h.double()@rows.T
  wnr=zh[torch.arange(len(idx)),idx]
  # lower bound on winner-minus-rival at independent mixtures, for each sample
  padding=diff@rows[:,:4].abs().T
  gap=wnr[:,None]-zh-padding-padding[torch.arange(len(idx)),idx][:,None]
  gap[torch.arange(len(idx)),idx]=float('inf')
  gap=gap.amin((1,2))
  return dict(n=len(idx),stable=int((gap>0).sum()),min=float(gap.min()),unresolved=torch.where(gap<=0)[0].tolist(),max_pad=float(padding.max()))
 a=hull(Z,S,H,expect)
 grid=hull(g[1],g[2]+branch(origin,g[1],p1),hidden(g,origin),g[5])
 # Independently check the midpoint formula against the original unmodified gates.
 test=(g[6][:,0]-g[6][:,1]).double()
 assert ((mid-test).abs()<r[-1]+.05).all()
 assert float(worst.min())>0
 result=dict(rows=len(raw),source=sha(source),pool=root,hidden=width,signed_min=float(worst.min()),
  actual_min=float(test.abs().min()),max_half_width=float(r.max()),delta_frob_floor=float(minradius.min()),
  fixed_midpoint_min=float(fixed.min()),actual_adapter_norm=float(norm(get(origin,p2))),
  max_adapter_norm=float(max(norm(get(q,p2)) for q in pool)),a=a,grid=grid)
 print(json.dumps(result,allow_nan=False))
bounds()
