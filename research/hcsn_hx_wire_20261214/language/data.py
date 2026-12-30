"""Canonical 90/5/5 contiguous character partitions. Build the vocabulary on train."""
import hashlib
import urllib.request
import numpy as np
URL="https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"
HASH="86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"
T=128

def corpus():
    raw=urllib.request.urlopen(URL,timeout=45).read()
    assert hashlib.sha256(raw).hexdigest()==HASH
    vec=np.frombuffer(raw,dtype=np.uint8)
    a,b=len(vec)*9//10,len(vec)*19//20
    alphabet=np.unique(vec[:a])
    assert np.array_equal(alphabet,np.unique(vec)) and len(alphabet)==65
    x=alphabet.searchsorted(vec)
    return (x[:a],x[a:b],x[b:]),len(alphabet)
    
def windows(x):
    n=(len(x)-1)//T
    return np.lib.stride_tricks.sliding_window_view(x,T+1)[::T][:n].copy()
