from pilot import *
def rich(x):
 I=np.amax(X[:,[9,11,13]],1)
 P=np.amax(X[:,[15,17]],1)
 J=np.amax(X[:,[23,25,27]],1)
 K=np.amax(X[:,[29,31]],1)
 return np.c_[x,I,P,I*P,J,K,J*K,X[:,47]*K]
linksX=[1,13,17,15,23,25,27,29,31,47]
idx=np.triu_indices(61,1)
def pair(x,H):
 a=np.isin(idx[0],H)|np.isin(idx[1],H)
 return np.c_[x,(X[:,idx[0][a]]*X[:,idx[1][a]])]
if __name__=='__main__':
 for tag,x in [('rich',rich(X)),('richL',rich(sub)),('co',pair(X,[1,13])),('co2',pair(X,[0,1,47])),('co3',pair(X,[13,15,17])),('co4',pair(X,[1,0,13])),('co5',pair(X,[0,13,15,17])),('co6',pair(X,[1,13,15,17])),('co7',pair(X,[9,11,13,15,17])),('co8',pair(X,[0,1,13,15,17,47]))]:
  for g in [[47],[0,47],[0,47,1],[]]:
   print(tag,g,end=' ');gate_loss(np.c_[x,np.ones(len(x))],X[:,g]@(1<<np.arange(len(g))),4,20)
