
def screen():
 mix,err=merge(pool)
 cand={'BA':mix,'factor':{k:torch.stack([q[k]for q in pool]).double().mean(0).float()for k in origin}}
 for p in (p1,p3,p2):
  cand[p]={k:mix[k] if k.startswith(p)else origin[k]for k in origin}
 for L in (2,4,8,16,32,64):cand['last%d'%L]=merge(pool[-L:])[0]
 m={'root':root,'err':err,'n':len(pool),'checks':[],'cases':list(cand)}
 res=[];actstats=[]
 for j,q in enumerate(pool+list(cand.values())):
  if j%12==0:guard()
  q=load(encode(q))
  early=logits(hidden(t,q),q)
  a=score_a(q)
  grid=logits(hidden(g,q),q);u=act(g[4],grid,q)
  if j==113:
   assert torch.equal(a,expect)
   for x,b in ((early,t[5]),(grid,g[5]),(u,g[6])):m['checks'].append(float((x-b).abs().max()))
  res.append(torch.cat([early,a]))
  actstats.append([int((grid.argmax(1)!=g[5].argmax(1)).sum()),int((u.argmax(1)!=g[6].argmax(1)).sum()),float((u-g[6]).abs().max()),float((u[:,0]-u[:,1]).abs().min())])
 m['action']=actstats
 out=torch.stack(res).numpy()
 assert torch.isfinite(torch.tensor(out)).all() and np.array_equal(out[113,177:],expect.numpy())
 export("family.npz",dict(y=Y.numpy(),t=times,ix=ix,score=out,meta=json.dumps(m)))
 print('verified',root,err,m['checks'],np.max(np.array(actstats),0))
 assert pin(cfg['latest']['path'],sha(source))==source
screen()
