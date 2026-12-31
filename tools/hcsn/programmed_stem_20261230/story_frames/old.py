"""Existing parent, given the same sentence normalization and question boundary."""
from frames import norm,split,D,Plan,no
from roles import Roles
import numpy as np,json
from split import h
def old(s,reader):
    b,q=split(norm(s))
    c=reader.choose(b,q)
    if not c.pair:return no(c.reason)
    return Plan(c.pair,((c.row,c.col,0,1),),c.reason)
def load_parent(s):
    b=s.read_bytes()
    assert h(b)==json.loads((D.parent/'story_tier/READ_10.json').read_bytes())['scores']
    scores=np.frombuffer(b,dtype='<f4').reshape(11,128,23)[:,:,:5]
    assert ((scores>0).sum(2)==1).all() and abs(scores).min()>=.90
    return scores.argmax(2)
