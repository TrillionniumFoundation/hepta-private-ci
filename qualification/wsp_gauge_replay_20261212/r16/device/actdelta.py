# Worst-case ACT margin loss from changing PRICE summaries. The fourth coordinate is fixed.
a=w['act_head.2.weight'].double().numpy().copy()
u=get(origin,p2);a[:,:u.shape[1]]+=u
r=abs(w['act_head.0.weight'][:,-4:-1].double().numpy())
d=abs(a[0]-a[1])
e=d@r
# GELU derivative max Phi(sqrt(2))+sqrt(2)*phi(sqrt(2)) < 1.129
print(json.dumps(dict(parent=sha(source),L=1.129,unscaled=e.tolist(),bound=1.129*e.sum(),shape=list(r.shape))))
