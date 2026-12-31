"""Rebuild the physical STAR model from the frozen final decisions and public source tables."""
from pathlib import Path
from hashlib import sha256
import json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2])]
import star_front as f
from meta_physical import SOURCE,need,h
from joint_fields import encode,unpack77
from late_pred import encode as donor
from late_optic import source
from dogo_physical import installable
from meta_hybrid import program
from meta_ready import add_ready

def digest(x):
    return sha256(x).hexdigest()

def replay(t,observed):
    info=h.frozen('meta_physical.json')
    bank=h.frozen('progress_select_counts.json')
    dogo=h.frozen('dogo_scores.json')['domains']
    japanese=h.frozen('meta_ja_counts.json')['modes']
    for k,(row,preference) in info['lanes'].items():
        if k.startswith('jp'):
            pack=np.asarray([x['full'] for x in japanese[k[2:]]],dtype=np.int64)
            state=pack[0]
            feeds=[pack[1],pack[2],pack[3],pack[4]+pack[5]]
        else:
            data=bank[k]
            state=np.asarray(data['initial'],dtype=np.int64)
            feeds=[dogo[k]['by']]+observed[k]+[z['full'] for z in data['windows'][:-1]]
        need(len(feeds)==(4 if k.startswith('jp') else 6),'rounds')
        w=np.zeros((8,4),dtype=np.int64)
        for j,item in enumerate(feeds):
            a=info['rounds'][j]['results'][k]
            feed=np.asarray(item,dtype=np.int64)
            need(np.array_equal(w,a['prior']) and np.array_equal(np.argmax(w,axis=1),a['choice']),'policy')
            arms=np.stack([state+feed,state,state//2+feed,feed])
            state=arms[np.repeat(a['choice'],4),np.arange(32)]
            if 'after' in a:
                w=np.trunc(3*w/4).astype(np.int64)+2*np.asarray(a['votes'])
                need(np.array_equal(w,a['after']),'votes')
        t[row:row+96,29:34]=installable(state)[1]
        v=w.reshape(32)+24
        t[preference:preference+32,:2]=np.c_[v%7,v//7]

def layout(typed,observed):
    need(digest(typed)=='0ae70585cb3da0b47a658f5bb2411ea3c15ec5c4606e050aad1fbea11ab81910','relations')
    k=unpack77(np.frombuffer(typed,dtype='i1'))
    t=np.zeros((1017,1017),dtype='<i8')
    t[:,2:29]=encode(k)
    src=h.frozen('lifetime_results.json')
    t[160:176,34:46]=donor(src['prior'],src['patch'])
    old=source()
    z=t[:,57:]
    for name,rows in h.roles().items():
        n,lo,hi=h.PLANS[name]
        z[:n,20+lo:20+hi]=rows
    z[:66,904:]=old['scope']
    z[66:83,5:20]=old['book']
    z[83:100,1:5]=old['reg']
    z[100:100+len(old['venue']),0]=old['venue']
    t[144:160,46:57]=np.array(old['opt']).T
    replay(t,observed)
    return t

def recover(root,typed,observed,export):
    t=layout(typed,observed)
    result=dict(numpy=np.__version__,fields=digest(t),weights=0)
    bank=h.m.Bank(root,h.SCALE,t)
    need(np.array_equal(h.read(bank)[0],t),'readback')
    child,_=program(bank)
    add_ready(child)
    spec=h.frozen('star_isolated.json')['manifest']
    result.update(anchor=child.digest(),anchor_match=child.digest()==spec['anchor'])
    active=f.configure(child)
    expected=np.asarray(spec['digits'],dtype='<i8').reshape(608,2)
    f.install(active,np.zeros_like(expected),expected)
    pin=active.digest()
    result.update(blank=active.base,blank_match=active.base==spec['blank'],pin=pin,pin_match=pin==spec['pin'],
                  act=active.actions()==h.frozen('meta_physical.json')['act'])
    need(np.array_equal(h.read(active)[0],t) and np.array_equal(f.read(active)[0],expected),'physical disagreement')
    with export.open('xb') as file:
        for row in active.prog.specs:
            result['weights']+=active.w[row.name].size
            file.write(active.w[row.name])
    need(result['weights']==100824092,'arity')
    SOURCE.check()
    return result
if __name__=='__main__':
    np.seterr(invalid='raise',over='raise')
    root=Path(sys.argv[1])
    if len(sys.argv)>3:
        # Same slices as below, for a transport with per-file limits.
        data=json.loads(Path(sys.argv[3]).read_bytes())
    else:
        data={k:[v['actual'] for v in s['outcomes']] for k,s in h.frozen('progress_first.json').items()}
    print(json.dumps(recover(root,sys.stdin.buffer.read(78310),data,Path(sys.argv[2])),sort_keys=True))
