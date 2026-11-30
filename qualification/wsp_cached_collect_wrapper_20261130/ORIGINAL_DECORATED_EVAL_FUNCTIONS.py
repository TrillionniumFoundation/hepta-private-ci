@torch.no_grad()
def collect(net,sets,use_head):
 return [torch.cat([(net(j,b) if use_head else net.feat(j,b)) for b in chunks(k,32)]) for j,k in enumerate(sets)]

def rank(q,g,role,n):
 mult=max(len(q),len(g))//n;perm=np.random.default_rng(93214+len(g)).permutation(len(g));rows=[]
 for ids in chunks(np.arange(len(q)),180):
  s=q[ids]@g.T;qq=torch.as_tensor(ids,device=dev)[:,None];gg=torch.arange(len(g),device=dev)[None,:]
  true=(qq==gg//mult if role in ['it','ia'] else (qq//mult==gg if role in ['ti','ai'] else qq==gg))
  order=torch.argsort(s[:,perm],dim=1,descending=True,stable=True);where=true[:,perm].gather(1,order).float().argmax(1)+1
  L=s/.15;nll=torch.logsumexp(L,1)-torch.logsumexp(L.masked_fill(~true,-torch.inf),1)
  rows.append(torch.stack([(where==1).float(),(where<=10).float(),1/where.float(),nll],dim=1).cpu().numpy())
 return np.concatenate(rows).reshape(n,-1,4).mean(1,dtype=np.float64)

def six(v):
 n=len(v[0]);pairs=[('it',0,2),('ti',2,0),('ia',0,1),('ai',1,0),('at',1,2),('ta',2,1)]
 data={k:rank(v[i],v[j],k,n) for k,i,j in pairs};s={k:a.mean(0).tolist() for k,a in data.items()}
 return {'mean_r10':float(np.mean([a[1] for a in s.values()])),'directions':s},data
