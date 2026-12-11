"""Exact signed integer checks on both preserved feature-variance certificates."""
from shared import *
from fractions import Fraction
from math import factorial
def check(X,shift):
    folder=HERE if shift==179 else BASE/'schedule'
    file=folder/'WITNESS.npz'
    expected={179:'30f32c008b191b68569a9b070cb145388cbc8312f0200d18954a6893dd8bc08c',
              71:'42cf0b963eeb432be20cf6aa27638addbe822a5d63753ec41a73c7fab1fe33af'}
    assert checksum(file)==expected[shift]
    witnesses=np.load(file,allow_pickle=False)
    T=(8*X).astype('i8')
    assert np.array_equal(X,T/8) and np.max(abs(T))<=8
    e_upper=Fraction(2718282,10**6)
    assert sum(Fraction(1,factorial(i)) for i in range(11))+Fraction(12,11*factorial(11))<e_upper
    records=[]
    for i,b in enumerate(split(shift)):
        z=np.delete(T,b,axis=0)
        n=len(z)
        norm=np.einsum('ij,ij->i',z,z)
        assert witnesses[str(i)].dtype==np.dtype('i4')
        r=witnesses[str(i)].astype('i8')
        assert r.sum()==0 and max(abs(r))<2**26 and n<1500
        d=int(r@norm-16*np.sum(abs(r@z)))
        s=int(r@r)
        assert d>0 and s>0
        max_dist=int(np.max(np.sum((8+abs(z))**2,axis=1)))
        assert max_dist<=15308
        if shift==179:assert (1000*d)**2>(1745*64)**2*n*s
        c=Fraction(d,1024)*(16-Fraction(max_dist,1024))/e_upper**15
        assert c**2>Fraction(35,10**9)**2*n*s
        records.append(dict(start=int(b[0]),n=n,min_numerator=d,squared_norm=s,max_distance_numerator=max_dist,
            distance_sd_bound=d/(64*np.sqrt(n*s)),response_sd_bound=d/(64*np.sqrt(n*s))*np.exp(-max_dist/1024.)/16.))
    out=dict(input_sha=INPUT,witness_sha=checksum(file),strict_sd_floor='35/1000000000',folds=records)
    write(folder/'VARIANCE.json',out,True)
    print(shift,checksum(folder/'VARIANCE.json'))
if __name__=='__main__':
    X,_=datasets()
    for shift in GROUPS:check(X,shift)
