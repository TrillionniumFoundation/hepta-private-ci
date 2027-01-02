"""Exact two-tau finite-edit check; no native/Rust/model execution."""
from fractions import Fraction as Q
import hashlib,itertools,json,time
from pathlib import Path
F=1<<37;M=1<<64;A=1<<27;T=86400000000;U=(1<<64)-1
started=time.perf_counter_ns()
counts=dict(small_closures=0,boundary_closures=0,prefixes=0,transitions=0,closed_values=0,equal_tau=0)
def tr(n,d): return (-1 if n<0 else 1)*(abs(n)//d)
def fr(x): return dict(numerator=str(x.numerator),denominator=str(x.denominator))
def pair(s,r,d,t,u,h):
 sn=tr(t*s+h*d,t+h);hn=tr(u*(s+r)+h*sn,u+h);return sn,hn-sn
def closed(ds,hs,t):
 out=Q(0)
 for i,d in enumerate(ds):
  w=Q(1) if i==0 else Q(hs[i-1],t+hs[i-1])
  for h in hs[i:]:w*=Q(t,t+h)
  out+=d*w
 return out
for m in [1,2,3,4]:
 for s,H,d,t,u,h in itertools.product(range(-m,m+1),range(-m,m+1),[-m,0,m],[1,2,3,7],[1,2,3,7],[1,2,3,7]):
  sn,rn=pair(s,H-s,d,t,u,h)
  assert abs(sn)<=m and abs(rn)<=2*m and abs(sn+rn)<=m
  counts['small_closures']+=1
points=[-M,-M+1,-1,0,1,M-1,M]
for s,H,d,t,u,h in itertools.product(points,points,[-A,-1,0,1,A],[1,2,65537,T],[1,2,65537,T],[1,2,U-T,U]):
 sn,rn=pair(s,H-s,d*F,t,u,h)
 assert abs(sn)<=M and abs(rn)<=2*M and abs(sn+rn)<=M
 assert abs(t*(s-d*F))<=2*T*M<(1<<102)
 assert abs(u*(H-sn))<=2*T*M<(1<<102)
 assert abs((u-t)*rn)<(1<<102) and u*F<(1<<74)
 counts['boundary_closures']+=1
cases=[
 ('zero',[0]*16,None),('positive',[A]*16,None),
 ('alternating',[A if i%2==0 else -A for i in range(16)],None),
 ('impulse',[A if i==3 else 0 for i in range(16)],None),
 ('staircase',[-A+2*A*i//15 for i in range(16)],None),
 ('sub_q24',[0,1,0,-1]*4,None),
 ('irregular',[((i*104729+13)**3%(2*A+1))-A for i in range(16)],None),
 ('maximum_clock_up',[-A,A],[U-1]),('maximum_clock_down',[A,-A],[U-1])]
taus=[1,2,7,65537,4294967297,T-1,T]
global_radius=Q(2)+Q(5*T-1,F)
max_error=Q(0);max_radius=Q(0);worst=None;histories=[]
for name,ds,given in cases:
 hs=given if given is not None else [1,2,7,65537,4294967313]*3
 for t,u in itertools.product(taus,taus):
  s=su=H=0;yt=yu=z=g=bt=bu=c=Q(0);clock=1
  for n,d in enumerate(ds):
   if n==0:s=su=H=d*F;yt=yu=z=Q(d)
   else:
    h=hs[n-1];at=Q(t,t+h);au=Q(u,u+h)
    old_delta=Q(s,F)-yt;old_gamma=Q(H-s,F)-(z-yt);os,oh=s,H
    s=tr(t*s+h*d*F,t+h);su=tr(u*su+h*d*F,u+h);H=tr(u*H+h*s,u+h)
    g=at*g+at*(1-at)*(yt-d)
    yt=at*yt+(1-at)*d;yu=au*yu+(1-au)*d;z=au*z+(1-au)*yt
    eta=Q(s)-(at*os+(1-at)*d*F);xi=Q(H)-(au*oh+(1-au)*s)
    assert Q(H-s,F)-(z-yt)==au*old_gamma+au*(1-at)*old_delta-au*eta/F+xi/F
    assert abs(eta)<1 and abs(xi)<1
    c=au*c+au*(1-at)*bt+(au+1)/F;bt=at*bt+Q(1,F);bu=au*bu+Q(1,F)
    clock+=h;counts['transitions']+=1
   r=H-s;k=Q(u-t,u)
   assert yu-yt==k*(z-yt)
   assert abs(Q(s,F)-yt)<=bt<=Q(t+1,F)
   assert abs(Q(su,F)-yu)<=bu<=Q(u+1,F)
   assert abs(Q(r,F)-(z-yt))<=c<=Q(3*u+1,F)
   assert abs(s)<=M and abs(H)<=M and abs(r)<=2*M and clock<=U
   estimate=Q((u-t)*r,u*F);gap=tr(su,F)-tr(s,F)
   radius=bt+bu+2+abs(k)*c;err=abs(gap-estimate)
   assert err<=radius<=global_radius
   if t==u:
    assert s==su and yt==yu and z-yt==g and gap==0;counts['equal_tau']+=1
   assert closed(ds[:n+1],hs[:n],t)==yt and closed(ds[:n+1],hs[:n],u)==yu
   counts['closed_values']+=2;counts['prefixes']+=1
   if err>max_error:
    max_error=err;worst=dict(history=name,event=n+1,t=t,u=u,gap=str(gap),estimate=fr(estimate),error=fr(err),radius=fr(radius))
   max_radius=max(max_radius,radius)
  histories.append(dict(history=name,t=t,u=u,events=len(ds),base_q61=str(s),candidate_q61=str(su),H_q61=str(H),R_q61=str(H-s)))
au=Q(T,T+1);old_2m_counter=au*(au+1)+au*Q(1,2)+au+1
assert old_2m_counter>4
changed_z=Q(3,4)*Q(1,6)+Q(1,4)*Q(1,4)
assert Q(2,3)*(changed_z-Q(1,4))==Q(-1,24)
assert Q(2)+Q(T+3,F)+(T-1)*Q(4,F)==global_radius
result=dict(schema='hepta.two-tau.finite-edit.exact-check.v1',status='passed',
 execution='Python arbitrary precision integers/Fraction; independent mathematical check',
 native_calls=0,rust_tests=0,old_R1_experiments=0,new_task_samples=0,
 counts=counts,history_cases=len(histories),global_q24_radius=fr(global_radius),
 global_q24_radius_decimal=float(global_radius),max_observed_error=fr(max_error),worst=worst,
 max_observed_radius=fr(max_radius),
 old_v4_2m_counterexample=dict(t=1,u=T,h=1,transitions=2,new_C_times_F=fr(old_2m_counter),old_bound_times_F=4,
 scope='Counterexample to the new outward-radius recurrence obeying the old bound; not a claim actual error exceeds it'),
 changed_u_counterexample=dict(t=1,candidate_taus=[2,3],drives=[0,1,0],steps=[1,1],
 actual_shadow_gap=fr(Q(0)),incorrect_final_factor_times_r=fr(Q(-1,24))),
 changed_drives_counterexample=dict(t=1,u=2,base_drives=[0,0],candidate_drives=[0,1],h=1,
 actual_shadow_gap=fr(Q(1,3)),incorrect_claim=fr(Q(0))),
 bounds=dict(filter_numerator=str(2*T*M),finite_edit_numerator=str(2*(T-1)*M),finite_edit_denominator=str(T*F)),
 histories=histories,elapsed_ns=time.perf_counter_ns()-started,
 checker_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
 limits=['No comparison to the prior 2016 edit panel','No native ABI or owner/checkpoint/cost qualification',
 'The rational estimate is not projected to integer','No computational advantage over direct candidate replay is proved'])
with Path(__file__).with_name('RESULT_R0.json').open('x') as f:f.write(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='histories'},indent=2))
