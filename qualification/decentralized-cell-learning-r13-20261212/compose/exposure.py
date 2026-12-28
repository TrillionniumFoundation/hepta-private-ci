"""Does a co-occurrence intervention itself delete the primitive labels?"""
from indirect import F,reduced,V,np,scenarios

def counts():
 for n in scenarios:
  a=[]
  for _,_,tr,te in F:
   ix,_=reduced(tr,n)
   a.append((V[ix,:5]>0).sum(axis=0))
  z=np.array(a)
  if n=='dialogue':assert not z[:,3].any()
  if n=='block':assert np.all(z>0)
  print(n,'N,E,U,O,R per outer training fold',np.min(z,axis=0),'to',np.max(z,axis=0))
if __name__=='__main__':counts()
