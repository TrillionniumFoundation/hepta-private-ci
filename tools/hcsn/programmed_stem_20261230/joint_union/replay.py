"""Reload physical daughter fields, verify isolation and all prior terminal scores."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from organ import M,load,source,sha,check,np,E,Cell
from pairing import save,encode

def rejected(fn,*args):
    try:fn(*args)
    except ValueError:return 1
    raise AssertionError('admitted invalid case')

def replay(work,epc,out,dense):
    root=work/'lp25'/'reversal'
    results=json.loads((E/'joint_belief_reversal'/'RESULTS.json').read_bytes())
    if dense:
        a,b=[(out/('0_'+str(i)+'.dense')).read_bytes() for i in (34,37)]
    else:a,b=source(epc,out)
    unit=Cell(a,b,'both')
    guard=load(epc,out,'guard')
    ear=load(epc,out,'ear')
    check(unit.selector==guard.selector and np.array_equal(unit.r,guard.r),'split guard')
    check(unit.epc==ear.epc==guard.epc)
    for act in ['ear','guard']:
        swapped=source(epc,out,act)
        check(swapped[0]==a)
        cut=np.frombuffer(b,'u1').copy()
        meta=M['changes'][int(act=='guard')]
        n=meta['offset']*8
        cut[n:n+8*meta['length']]=0
        check(cut.tobytes()==swapped[1],'delete')
    refused=rejected(ear.decide,np.ones((1,64),'i1'))+rejected(guard.hear,b'')
    for name in ['ear','guard']:
        refused+=rejected(Cell,a,b,name)
        refused+=rejected(Cell,*source(epc,out,name),'both')
    for token in [0,5429,5504,6440,6527,6528,7565,8716,8717,8959]:
        p=token*8
        refused+=rejected(Cell,a,b[:p]+bytes([1-b[p]])+b[p+1:],'both')
    for arg in [np.ones((0,8),'i1'),np.ones((1,129),'i1'),np.ones((1,8),'f8'),np.zeros((1,8),'i1')]:
        refused+=rejected(unit.decide,arg)
    check(refused==20)
    ear_values=[]
    for i in range(480):
        data=(work/'joint_listen'/'held'/('u%03d.bin'%i)).read_bytes()
        r=ear.hear(data)
        check(r==unit.hear(data))
        ear_values.append(-1 if r['digit'] is None else r['digit'])
    audio=sha(np.array(ear_values,'<i2').tobytes())
    check(audio==json.loads((D/'ISSUED.json').read_bytes())['audio'])
    windows=[]
    for j,rec in enumerate(results['rows']+results['counter']):
        with np.load(root/(str(j)+'.npz'),allow_pickle=False) as f:
            x=f['x']
            check(sha(x.tobytes())==rec['x'])
            changes={}
            for k in ([0] if j<14 else [0,1,4,8,16]):
                v=x.copy()
                if k:v[:,-k:]*=-1
                z=unit.decide(v)
                twin=guard.decide(v)
                check(all(np.array_equal(twin[name],z[name]) for name in z))
                bits={}
                for name in ('hcsn','ewma'):
                    if j<14:
                        value=sha(z[name].astype('<f8').tobytes())
                        check(value==rec['arms'][name+'_guard']['digest'])
                        check(np.array_equal(z['vote'],f['vote']))
                    else:
                        label=np.where(z[name]>0,1,-1).astype('i1')
                        check(np.array_equal(label,f[name+'_guard_'+str(k)]))
                        value=sha(label.tobytes())
                    bits[name]=value
                bits['vote']=sha(z['vote'].tobytes())
                changes[str(k)]=bits
        windows.append(dict(rows=len(x),source=rec['x'],scores=changes))
        print(j,len(x),flush=True)
    return dict(refused=refused,clock=sha(a),page=sha(b),selector=unit.selector.hex(),audio=audio,windows=windows)
if __name__=='__main__':
    paths=list(map(Path,sys.argv[1:4]))
    run=replay(*paths,'--dense' in sys.argv)
    save(paths[2]/'ISOLATION.json',encode(run))
    print(sha(encode(run)),flush=True)
