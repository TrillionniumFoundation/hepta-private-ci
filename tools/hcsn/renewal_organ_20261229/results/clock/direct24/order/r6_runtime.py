"""Process-level fast-cell child. Move a live stream only by replaying its observations."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r6_patch as patch
import r5_live as z
HASH='b4f978dbd328a6ac2819cd494aa953a038635e8266f3db9c16f84e0724b3e8b3'
DELTA='83d301e799476ea171fbbc4e37199760ac3c0fd472dcf8343c6bcfba7e8119d4'
def data(name,pin):
    raw=(HERE/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError(name)
    return json.loads(raw)
def load():
    record=data('r6_delta.json',DELTA)
    parent=patch.m.o.load_cells()['fast']
    child=patch.apply(parent,record)
    answer=data('r6_checked.json',HASH)['fast']
    w=bytes.fromhex(answer['u8_hex'])
    if hashlib.sha256(w).hexdigest()!=answer['sha256']:raise ValueError('r6 readout')
    return parent,child,w
def start(cell):
    return cell.initial(),0
def feed(cell,state,sign):
    st,c=state
    k=z.feed(c,sign)
    vec=np.zeros(32)
    vec[0]=sign
    _,st,_=cell.step(vec,st)
    return st,k
def query(cell,state,weights):
    st,c=state
    if st.cursor not in (64,96,128):raise ValueError('query time')
    if st.cursor==64:
        if not c&z.TAG or c&31!=16:raise ValueError('cursor')
    elif c&z.TAG or c&255!=st.cursor:raise ValueError('cursor')
    _,last,_=cell.step(np.zeros(32),st)
    s=1 if last.boundary[0,0]>last.boundary[0,1]else -1
    return s if weights is None else z.act(c,s,weights)
def run(cell,X,w):
    s=start(cell)
    for sign in X:s=feed(cell,s,int(sign))
    return query(cell,s,w)
