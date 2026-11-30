class Mix(nn.Module):
    def __init__(self,width,kind,bank,dt):
        super().__init__();self.kind=kind;self.w=width
        if kind=='attention':
            self.inp=nn.Linear(width,3*width,dtype=dt);self.fb=nn.Linear(width,width,dtype=dt)
        else:
            self.inp=nn.Linear(width,2*width,dtype=dt);self.fb=nn.Linear(width,2*width,dtype=dt)
        if kind=='full':
            grid,eq,cd,met=bank
            for name,arr in [('at',grid),('edges',np.arange(12)*.10),('equity',eq),('loss',cd),('reset',np.eye(12)[4])]:
                self.register_buffer(name,torch.tensor(arr,dtype=dt))
            self.B=met['B']
    def transport(self,drift):
        step=.25;vol=.25;span=vol*math.sqrt(step)
        x=self.at[None,None,:];m=drift[:,:,None]
        refl=torch.exp(-2*m*x/(vol**2))
        edge=self.edges.view(1,1,1,-1)
        right=Phi((x[:,:,:,None]+step*m[:,:,:,None]-edge)/span)-refl[:,:,:,None]*Phi((-x[:,:,:,None]+step*m[:,:,:,None]-edge)/span)
        raw=torch.cat((right[:,:,:,:-1]-right[:,:,:,1:],right[:,:,:,-1:]),-1)
        h=Phi((-x-step*m)/span)+refl*Phi((-x+step*m)/span)
        h=h.clamp(0,1)
        pos=raw.clamp_min(0)
        K=pos*((1-h)/pos.sum(-1).clamp_min(torch.finfo(drift.dtype).tiny))[:,:,:,None]
        return K,h,raw
    def series(self,seq,live,refractory,last,fire):
        vals=[]
        proj=self.inp(seq)
        for drive in proj.unbind(1):
            if self.kind=='lif':
                cur,threshold=(drive+self.fb(last)).chunk(2,-1)
                voltage=.72*refractory+cur
                gap=voltage-(.32+.3*threshold.sigmoid())
                hard=(gap>=0).to(gap.dtype)
                surrogate=(4*gap).sigmoid()
                pulse=hard+(surrogate-surrogate.detach())
                refractory=voltage*(1-pulse);last=pulse
            else:
                factor=last.exp()
                E=(live*self.equity).sum(-1)*factor
                L=(live*self.loss).sum(-1)*factor
                rec=self.fb(last+.2*fire+.15*E/(1+E)-.25*L/(1+L))
                signal,physical=(drive+rec).chunk(2,-1)
                mark=.085*signal.tanh()
                # With P,C multiplied by exp(mark), the exact endogenous wall is B*exp(mark).
                mean=(live*self.at).sum(-1)/live.sum(-1).clamp_min(1e-8)
                drift=-.025+.04*physical.tanh()+.08*E/(1+E)*(.45-mean)-.12*L/(.1+L)+(last-mark)/.25
                release=.27*refractory
                if self.use_fused:
                    live,fire=gk.fused_advance(live,drift,refractory,self.at,self.edges,self.reset)
                else:
                    K,hit,_=self.transport(drift);fire=(live*hit).sum(-1)
                    live=torch.einsum('bwi,bwij->bwj',live,K)+release[:,:,None]*self.reset
                refractory=refractory+fire-release;last=mark
            vals.append(last)
        return torch.stack(vals,1),live,refractory,last,fire
    def attend(self,seq):
        b,t,d=seq.shape
        reshape=lambda v:v.reshape(b,t,2,d//2).transpose(1,2)
        q,k,v=self.inp(seq).chunk(3,-1)
        h=F.scaled_dot_product_attention(reshape(q),reshape(k),reshape(v))
        return seq+self.fb(h.transpose(1,2).reshape(b,t,d))
    def forward(self,seq,seg):
        if self.kind=='attention':
            return checkpoint(self.attend,seq,use_reentrant=False) if seg else self.attend(seq)
        b,t,d=seq.shape
        zeros=seq.new_zeros((b,d))
        live=self.reset.expand(b,d,-1).contiguous() if self.kind=='full' else zeros
        states=(live,zeros,zeros,zeros);outs=[]
        for v in seq.split(8 if seg else t,dim=1):
            row=checkpoint(self.series,v,*states,use_reentrant=False) if seg else self.series(v,*states)
            outs.append(row[0]);states=row[1:]
        return torch.cat(outs,dim=1)


class ScaleNet(nn.Module):
 def __init__(self,kind):
  super().__init__();d=width;self.kind=kind;self.maps=nn.ModuleList(nn.Linear(c,d) for c in [48,48,7]);self.cells=nn.ModuleList(Mix(d,'full' if kind=='noprice' else kind,bank,torch.float32) for _ in range(2));self.head=nn.ModuleList(nn.Linear(64,16,bias=False) for _ in range(3));g=torch.Generator().manual_seed(30047)
  self.register_buffer('proj',((torch.randint(2,(2*d,64),generator=g).float()*2-1)/(2*d)**.5));self.register_buffer('center',torch.zeros(3,64))
  t=torch.arange(8)[:,None]*torch.exp(-math.log(10000)*torch.arange(0,d,2)/d);self.register_buffer('pos',torch.stack([t.sin(),t.cos()],-1).flatten(1))
  for m in self.cells:
   m.use_fused=fused
   if kind=='noprice':m.equity.zero_();m.loss.zero_()
 def feat(self,j,idx):
  inp=B[j][idx];mask=torch.ones(inp.shape[:2],device=dev,dtype=torch.bool) if M[j] is None else M[j][idx];h=self.maps[j](inp)
  if self.kind=='attention':h=h+self.pos
  for m in self.cells:
   if self.kind=='attention':
    n,t,d=h.shape;hh=lambda x:x.reshape(n,t,2,d//2).transpose(1,2)
    q,k,v=m.inp(h).chunk(3,-1);u=F.scaled_dot_product_attention(hh(q),hh(k),hh(v),attn_mask=mask[:,None,None,:]);h=h+m.fb(u.transpose(1,2).reshape(n,t,d))
   else:h=m(h,False)
  count=mask.sum(1).clamp_min(1);w=torch.cat([(h*mask[:,:,None]).sum(1)/count[:,None],h[torch.arange(len(h),device=dev),count-1]],1)
  return w@self.proj
 def forward(self,j,idx):return F.normalize(self.head[j](self.feat(j,idx)-self.center[j]),dim=1,eps=1e-7)

