"""Prospectively specified lag test with frozen HIA, prefix edit and comparator controls."""
from field import *
import argparse,tempfile


def book(entry,folder,controllers):
    data=(folder/entry['file']).read_bytes()
    check(len(data)==entry['bytes'] and sha(data)==entry['sha256'],'book')
    rows=[data[k:k+WIDTH] for k in intervals(entry)['positions']]
    check(len(rows)==N and all(len(r)==WIDTH for r in rows),'window')
    prefix=[Prefix(r[:64]) for r in rows]
    common=[r[64:] for r in rows]
    ev=np.stack([evidence((prefix[i],prefix[i-1]),x) for i,x in enumerate(common)])
    edits=hashlib.sha256()
    largest=0
    for p in prefix:
        b=p.wire()
        edits.update(struct.pack('<I',len(b)))
        edits.update(b)
        largest=max(largest,len(b))
    targets=np.array([list(x[1:]) for x in common],dtype='u1')
    results=[]
    peak=error=0.
    for f,physical,direct,_ in controllers:
        keys=np.array([f.encode(row[:-1]) for row in common])
        prior=np.stack([physical[keys,targets],direct[keys,targets]])
        losses,max_cost=trajectory(prior,ev)
        peak=max(max_cost,peak)
        error=max(error,float(np.abs(losses[0]-losses[1]).max()))
        results.append(np.stack([losses[:,:,t:t+64].mean(2) for t in LAGS],axis=2))
    return np.stack(results),dict(id=entry['id'],wire_stream=edits.hexdigest(),peak_wire=largest,
       aligned_duplicate_prefixes=sum(row[:64]==rows[i-1][:64] for i,row in enumerate(rows)),
       unique_windows=len(set(rows)),peak_regret=peak,formula_max_nll_gap=error)


def compare(values):
    check(values.shape==(21,3,2,128,4,7) and np.all(np.isfinite(values)) and
          np.all(values>=0),'panel')
    authors=values.mean(axis=3)
    def stats(a):
        by_arm={}
        for i,name in enumerate(ARMS):
            u=a[:,i]-a[:,0]
            loo=(u.sum()-u)/(len(u)-1)
            by_arm[name]=dict(nll=float(a[:,i].mean()),gain=float(u.mean()),wins=int((u>0).sum()),
                      losses=int((u<0).sum()),min_excluding_one=float(loo.min()),
                      passes=bool(u.mean()>.0001 and (u>0).sum()>=16 and loo.min()>0))
        return by_arm
    report={}
    for i,size in enumerate(SIZES):
        report[size]={k:{str(lag):stats(authors[:,i,m,t,:]) for t,lag in enumerate(LAGS)}
                      for m,k in enumerate(['physical','formula'])}
    primary=report[SIZES[0]]['physical']['256']
    return dict(primary=all(primary[k]['passes'] for k in ['wrong','absent']),
                stronger=primary['unit']['passes'],scores=report)


def run(folder,out):
    check(json.loads((ROOT/'windows.json').read_bytes())==roster(),'manifest')
    for line in (ROOT/'FREEZE.sha256').read_text().splitlines():
        h,f=line.split()
        check(sha((ROOT/f).read_bytes())==h,'freeze')
    out.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(tmp)
        models=[parent(size,op) for size in SIZES]
    values=[]
    details=[]
    for i,entry in enumerate(BOOKS):
        v,r=book(entry,folder,models)
        values.append(v)
        details.append(r)
        print(i+1,r,flush=True)
    a=np.stack(values)
    report=compare(a)
    report.update(books=details,sha256=digest(a),parents=[m[-1] for m in models],native=op.report,
                  sizes=SIZES,lags=LAGS,arms=ARMS,shape=a.shape,authority='DENY_ALL',actions=0)
    with (out/'results.npz').open('xb') as dst:np.savez_compressed(dst,loss=a)
    with (out/'summary.json').open('x') as dst:json.dump(report,dst,indent=2,allow_nan=False)
    print(report['primary'],report['stronger'],report['scores'][SIZES[0]]['physical']['256'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('books',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    run(args.books,args.out)
