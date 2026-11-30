def objective(v):
 y=torch.arange(len(v[0]),device=dev);ss=[a@b.T/.15 for a,b in [(v[0],v[1]),(v[0],v[2]),(v[1],v[2])]]
 return sum((F.cross_entropy(s,y)+F.cross_entropy(s.T,y)) for s in ss)/6
