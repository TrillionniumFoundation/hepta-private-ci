"""Shared-queue gate and an interactive, indefinitely handable synthetic stream."""
import numpy as np
from q_core import W,need,sha
class Gate:
    def __init__(self,C,ban,r,q=0,start=1,edited=True):
        if type(C)is not int or C<1 or not 0<r<1 or not 0<=q<=C or start not in (0,1)or not 0<=ban<65536:
            raise ValueError('outside gate profile')
        self.C,self.ban,self.r,self.q,self.active,self.edited=C,ban,r,q,start,edited
        self.count=dict(offered=0,accepted=0,extra=0,blocked_cap=0,blocked_calendar=0,max_debt=q)
    def next(self,local,request):
        if local not in range(16)or request not in (0,1):raise ValueError('request')
        # Last pair is also the first pair of the next lease. Apply both constraints.
        locked=((self.ban>>local)&1)or(local>=14 and (self.ban>>(local-14))&1)
        old=self.q;inc=int(self.edited and self.active)
        accept=int(request);c=self.count
        c['offered']+=int(request)
        if request and inc:
            if old==self.C:
                c['blocked_cap']+=1;accept=0
            elif locked:
                c['blocked_calendar']+=1;accept=0
        c['accepted']+=accept
        c['extra']+=accept*inc
        self.q=max(0,old+accept*(1+inc)-1)
        c['max_debt']=max(c['max_debt'],self.q)
        return float(1+self.r*(self.q-old))
    def respond(self,result):
        self.active=int(result[0])
def process(m,gate,environment,offers):
    need(len(offers)==2*len(environment),'pair length')
    state=m.before;prev=0;local=0;roll=0
    pulses=[];responses=[];debt=[];oracle=0;fail=0
    for i,signal in enumerate(environment):
        # The external environment reacts to the previous second answer.
        bit=signal^prev
        step=[gate.next(local+k,offers[2*i+k])for k in (0,1)]
        debt.append(gate.q)
        pulses.append(bit)
        def pair(s):
            r,_=m.tick(s,bit,step[0])
            z,x=m.tick(r,None,step[1])
            return z,tuple(map(int,(W@x)>0))
        state,out=pair(state)
        responses.append(out)
        gate.respond(out);prev=out[1]
        # This diagnostic is not visible to the controller.
        fail+=int(out!=(bit,oracle));oracle=bit
        local+=2
        if local==16:
            state,fresh=pair(m.before)
            need(fresh[0]==out[0],'latest at overlap')
            local=2;roll+=1
    return pulses,responses,debt,dict(gate.count,rollovers=roll,local_mistakes=fail)
def interactive(m,case,C,ban,r):
    d=case['depth']
    ref=[(case['code']>>k)&1 for k in reversed(range(d))]
    inputs=[v^(ref[i-2] if i>=2 else 0) for i,v in enumerate(ref)]
    rng=np.random.default_rng(293)
    inputs+=rng.integers(0,2,128-len(inputs)).tolist()
    req=[(case['offers']>>j)&1 for j in range(2*d)]+(rng.random(256-2*d)<.81).astype(int).tolist()
    out={}
    for which,mask,edited in [('old',0,False),('edited',0,True),('admitted',ban,True),('rollback',0,False)]:
        gate=Gate(C,mask,r,case['debt'][0],case['initial_active'],edited)
        p,v,q,s=process(m,gate,inputs,req)
        if which=='old':p0,v0,q0=p,v,q
        first=lambda a,b:next((i for i,(x,y)in enumerate(zip(a,b))if x!=y),None)
        out[which]=dict(s,pulse_disagreements=sum(x!=y for x,y in zip(p,p0)),
            response_disagreements=sum(x!=y for x,y in zip(v,v0)),
            first_response=first(v,v0),first_pulse=first(p,p0),
            queue_at_reads=q[:d+2],pulse_prefix=p[:d+2],response_prefix=v[:d+2],
            trace=sha(np.array([p,*zip(*v),q],dtype='u1').tobytes()))
    need(out['edited']['response_disagreements']>0 and out['edited']['pulse_disagreements']>0,'reaction')
    need(out['admitted']['response_disagreements']==out['admitted']['local_mistakes']==0,'protected')
    need(out['rollback']==out['old'],'cold rollback')
    return out
