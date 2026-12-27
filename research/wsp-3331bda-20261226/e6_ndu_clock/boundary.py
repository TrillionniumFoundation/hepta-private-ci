"""Smallest change in Q32 discount for the uniform suffix guarantee."""
from clock_eval import Q,C,Engine,N,BINARY

def trial():
    e=Engine(N,expected_binary=BINARY)
    for x in (1,0,-1):
        d=Q-C+x
        parent=(((-C,d),(-C,d)),-Q,-2*Q,2*Q)
        child=(((-C,d),),-Q,-2*Q,2*Q)
        fixed=(((-C,d),(0,d)),-Q,-2*Q,2*Q)
        assert e.compare(parent,child)['delta']==x
        exact=e.compare(parent,fixed)['delta']
        assert exact>0
        print(d,x,exact)

if __name__=='__main__':trial()
