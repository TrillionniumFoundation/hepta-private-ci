def objective(v):
 y=torch.arange(len(v[0]),device=dev);ss=[a@b.T/.15 for a,b in [(v[0],v[1]),(v[0],v[2]),(v[1],v[2])]]
 return sum((F.cross_entropy(s,y)+F.cross_entropy(s.T,y)) for s in ss)/6
def cached(net,sets,mb=8):
 with torch.no_grad():v=[torch.cat([net(j,k) for k in chunks(idx,mb)]) for j,idx in enumerate(sets)]
 leaves=[x.detach().requires_grad_(True) for x in v];loss=objective(leaves);grad=torch.autograd.grad(loss,leaves)
 for j,idx in enumerate(sets):
  for k,g in zip(chunks(idx,mb),grad[j].split(mb)):net(j,k).backward(g)
 return float(loss)
