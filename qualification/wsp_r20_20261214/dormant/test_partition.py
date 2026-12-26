from partition import partition, real, END, Q, np
from exact_pay import totals

def test():
    z=np.zeros(7)
    t=np.array([1.,0,0,0,0,0,0])
    a=list(map(Q,[1,-2,0,0,0,0,0]))
    b=list(map(Q,[-1]*7))
    c=[i-j for i,j in zip(a,b)]
    steps,_,_=partition(z,t,[a,b,c])
    assert len(steps)==2
    (left,m,wait),(n,right,call)=steps
    assert left==-END and right==END and m+1==n
    assert real(m)<np.log(2)<real(n) and wait==0 and call==1
    assert real(-END)==-8 and real(END)==8
    assert real(-1)==-2**-149 and real(0)==0 and real(1)==2**-149
    zero=[Q(0)]*7
    for row,ans in (([zero,zero,zero],0),([b,b,zero],0),([b,[-v for v in b],b],-1),
                    ([[-v for v in b],[-v for v in b],zero],1)):
        assert partition(z,t,row)[0]==[[-END,END,ans]]
    y=np.zeros((120,3,2))
    y[0,:,0]=.25
    y[0,0,:]=np.nan
    acts=np.zeros((3,120),int)
    acts[1,0]=1
    acts[2,0]=-1
    assert totals(acts,y).tolist()==[0,4,0]
    print('PASS boundary cut, ties, subnormal endpoints, exact fees and missing settlement')

if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    test()
