# Append to the common checkpoint reader as explained in README.md.
def cross(ts,H):
 c=H.double().numpy();ts=np.array(ts,dtype='<i8')
 d=norm(c[:,:,None,:]-c[:,None,:,:],axis=-1)
 q=np.array([d[:,:j,j:].max((1,2)) for j in range(1,7)]).T
 assert np.all(q>0)
 return ts,np.ceil(q*1e6).astype('<i4')
ga=np.array(g[0]);aa=np.array([keep[i]['anchor_ms'] for i in ix])
data0={}
for name,u,x in [('grid',ga,hidden(g,origin)),('A',aa,H)]:
 data0[name+'_ts'],data0[name+'_d']=cross(u,x)
assert pin(cfg['latest']['path'],sha(source))==source
emit(data0)
