"""Attempt to compress the complete four-member family using the same optimizer."""
from finish import *
class Three(Finish):
    def __init__(self,B,seed):
        super().__init__(B,seed)
        self.k=3

def attempt(tasks,which,steps):
    B=[system4(t) for t in tasks]
    init=[rawdelta(r) for r in get('four.json')]
    if which<4:
        del init[which]
    else:
        g,init,missing=pack(B,priority(B),3)
    fit=Three(B,5943+which)
    z=fit.solve(init,steps)
    if z is not None:
        return certificate(tasks,*z)
if __name__=='__main__':
    tasks,_=data()
    now=clock()
    for idx in map(int,sys.argv[2:]):
        print('try',idx,flush=True)
        result=attempt(tasks,idx,int(sys.argv[1]))
        if result is not None:
            save('three.json',result,'run')
            break
    print('cpu',(clock()-now)*1.e-9,flush=True)
