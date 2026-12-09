"""Separate eight-city calibration check with known perimeter and exact independent DP."""
import itertools
from fractions import Fraction
from task import INT,LIB,advance,distance,length

n=8
pts=[(0,0),(4,0),(8,0),(8,4),(8,8),(4,8),(0,8),(0,4)]
tab=[[distance(a,b) for b in pts] for a in pts]
dp={(1<<i,i):tab[0][i] for i in range(1,n)}
for size in range(2,n):
    for seq in itertools.combinations(range(1,n),size):
        mask=sum(1<<v for v in seq)
        for v in seq:dp[mask,v]=min(dp[mask^(1<<v),u]+tab[u][v] for u in seq if u!=v)
opt=min(dp[(1<<n)-2,i]+tab[i][0] for i in range(1,n))
brute=min(length(tab,(0,*x)) for x in itertools.permutations(range(1,n)))
assert len(dp)==448 and opt==brute==32
class Fixture:pass
g=Fixture();g.n=n;g.tab=tab;g.d=(INT*(n*n))(*(v for r in tab for v in r))
g.near=(INT*(n*(n-1)))(*(j for i in range(n) for j in sorted((k for k in range(n) if k!=i),key=lambda k:(tab[i][k],k))))
initial=[0,4,1,5,2,6,3,7];s=(INT*195)()
for i,j in enumerate(initial):s[i]=s[96+i]=j
s[192]=s[193]=length(tab,initial);c=[0]*6
for i in range(128):
    advance(g,s,0,['tiny',i],1,c)
    assert length(tab,list(s[:n]))==s[192] and length(tab,list(s[96:96+n]))==s[193]
    assert sorted(s[:n])==list(range(n)) and sorted(s[96:96+n])==list(range(n))
assert s[193]<length(tab,initial) and s[193]>=opt
print({'separate_tiny_graph':True,'exact_optimum':opt,'dp_entries':len(dp),'permutations':5040,'tiny_candidate_attempts':c[0],'return':s[193]})
