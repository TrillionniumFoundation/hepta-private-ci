"""Exact code for all equality-peer queries on one fixed ordered column."""
from functools import cache
@cache
def tails(length,k):
    if length<0 or k<0:raise ValueError('domain')
    if not length:return 1
    return k*tails(length-1,k)+tails(length-1,k+1)
def encode(tags):
    """0 = missing. Singleton tags and missing values have no peers."""
    symbols={};word=0;n=len(tags)
    for i,x in enumerate(tags):
        key=(0,i)if not x else(1,x)
        k=len(symbols)
        j=symbols.setdefault(key,k)
        word+=j*tails(n-i-1,k)
    return word
def decode(n,word):
    """Positive canonical class IDs. Missing rows return singleton IDs."""
    if not 0<=word<tails(n,0):raise ValueError('invalid code')
    k=0;out=[]
    for i in range(n):
        step=tails(n-i-1,k)
        j=min(k,word//step);word-=j*step
        out.append(j+1);k+=int(j==k)
    return out
def peers(tags,seed):
    active={tags[j]for j in seed}-{0}
    return {i for i,x in enumerate(tags)if x in active and i not in seed}
