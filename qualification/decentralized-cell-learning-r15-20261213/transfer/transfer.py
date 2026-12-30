"""Transfer the existing R15 fits to local optdigits. Never export pixels."""
import csv
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import tempfile
import time

if not __debug__:
    raise RuntimeError('assertions required')
HERE = Path(__file__).resolve().parent
R15 = Path(os.environ.get('R15',HERE.parent)).resolve()
sys.path.insert(0,str(R15/'refit'))
from hybrid import gates,library,np,design,tune,refit
from sklearn.datasets import load_digits
import sklearn
import scipy


def sha(x):
    return hashlib.sha256(x).hexdigest()


assert sha((HERE/'design.md').read_bytes())=='a0ce3d01e7055fdbf2cbc522c97f44f9c707524dac876a77c8e9e58009132ce1'
DATA = load_digits()
y = np.ascontiguousarray(DATA.target,dtype='u1')
assert DATA.data.shape==(1797,64) and y.min()==0 and y.max()==9
N = len(y)
PIX = np.delete(DATA.data,[0,7,56],axis=1)
BIN = np.ascontiguousarray(PIX>=8,dtype='u1')
GRAY = PIX/16.
SEEDS = [13,17,23]
MODES = ['linear','random','gate','gate4','gate8','cold4','cold8','cold16','cold32',
         'cold64','cold128','gray_linear','gray_cold16','gray_cold64','gray_cold128']
COLUMNS = ['seed','fold','mode','train','test','purged','cpu_ns','predict_ns',
           'digest',*['wrong'+str(k) for k in range(10)]]


def folds():
    duplicate = np.unique(BIN,axis=0,return_inverse=True)[1].ravel()
    pieces = np.array_split(np.arange(N),10)
    seen = np.zeros(N,int)
    for f,te in enumerate(pieces):
        allowed = np.concatenate([part for j,part in enumerate(pieces) if abs(j-f)>1])
        tr = allowed[~np.isin(duplicate[allowed],duplicate[te])]
        seen[te]+=1
        assert not np.intersect1d(duplicate[te],duplicate[tr]).size
        assert not np.intersect1d(tr,te).size and len(tr)>0
        yield f,tr,te,len(allowed)-len(tr)
    assert np.all(seen==1)


def train(method,data,label,seed,engine):
    # Both arguments contain training examples only, in identical row order.
    x = np.column_stack((data,np.ones(len(data))))
    r = np.random.default_rng(seed)
    target = np.eye(10)[label]
    if method=='linear':
        a = np.zeros((62,48))
        return a,refit(x,a,target)
    if method.startswith('gate'):
        assert data.dtype==np.uint8 and data.shape[1]==61 and data.max()==1
        # gates.pencil uses a fixed 27-column counting kernel. The 17 unused
        # columns are exactly zero in the label moments, residual and readout.
        gates.X = np.ascontiguousarray(data)
        gates.y = np.ascontiguousarray(label)
        gates.Y = np.eye(27)[label]
        a,b,n = gates.fit(np.arange(len(data)),27,engine,2)
        assert n==48 and not np.any(b[:,10:])
        b = b[:,:10].copy()
        if method=='gate':
            return a,b
    else:
        a = r.normal(size=(62,48))*np.sqrt(2/62)
        if method=='random':
            return a,refit(x,a,target)
        b = r.normal(size=(110,10))/np.sqrt(110)/4
    return tune(x,target,a,b,int(method[4:]),True,seed)


def trial():
    rng = random.Random(1531)
    with tempfile.TemporaryDirectory() as folder:
        engine = library(folder)
        for seed in SEEDS:
            for f,tr,te,purged in folds():
                order = MODES.copy()
                rng.shuffle(order)
                for mode in order:
                    data = GRAY if mode.startswith('gray_') else BIN
                    method = mode.removeprefix('gray_')
                    start = time.process_time_ns()
                    a,b = train(method,data[tr],y[tr],seed,engine)
                    trained = time.process_time_ns()
                    x = np.column_stack((data[te],np.ones(len(te))))
                    p = (design(x,a)@b).argmax(1).astype('u1')
                    end = time.process_time_ns()
                    assert a.shape==(62,48) and b.shape==(110,10)
                    wrong = np.bincount(y[te][p!=y[te]],minlength=10)
                    yield [seed,f,mode,len(tr),len(te),purged,trained-start,end-trained,
                           sha(p.tobytes()),*wrong.tolist()]
            print('finished',seed,flush=True)


def rows_as_text(batch):
    return [dict(zip(COLUMNS,map(str,row),strict=True)) for row in batch]


def compare(rows,replayed):
    def stable(source):
        return [{k:v for k,v in r.items() if not k.endswith('_ns')} for r in source]
    assert stable(rows)==stable(rows_as_text(replayed))


def report(rows,modes=MODES,*,auxiliary=False):
    methods = modes
    indices = list(folds())
    assert len(rows)==len(SEEDS)*len(indices)*len(methods)
    shape = [(f,len(tr),len(te),purged) for f,tr,te,purged in indices]
    score = np.full((len(methods),len(SEEDS),10,10),-1,dtype='i8')
    cpu = np.zeros((len(methods),len(SEEDS),10,2),dtype='i8')
    by_class = np.stack([np.bincount(y[te],minlength=10) for _,_,te,_ in indices])
    assert (by_class>0).all()
    labels = by_class.sum(0)
    deterministic = {}
    for row in rows:
        mode = row['mode']
        i,j,k = methods.index(mode),SEEDS.index(int(row['seed'])),int(row['fold'])
        assert tuple(int(row[z]) for z in ('fold','train','test','purged'))==shape[k]
        assert np.all(score[i,j,k]==-1)
        score[i,j,k]=[int(row['wrong'+str(z)]) for z in range(10)]
        cpu[i,j,k]=[int(row['cpu_ns']),int(row['predict_ns'])]
        assert len(bytes.fromhex(row['digest']))==32
        if mode in ('gate','linear','gray_linear','pair'):
            assert deterministic.setdefault((mode,k),row['digest'])==row['digest']
    assert np.all(score>=0) and np.all(score<=by_class) and np.all(cpu>0)
    duration = np.median(cpu.sum(2),axis=1)
    misses = score.sum((1,2,3))
    all_hits = by_class-score
    summary = {}
    for i,m in enumerate(methods):
        wrong = score[i].sum((0,1))
        summary[m] = dict(
            success_pct=round(float(100*(1-misses[i]/(N*len(SEEDS)))),5),
            correct_seeds=all_hits[i].sum((1,2)).tolist(),
            wrong_by_class_across_seeds=wrong.tolist(),
            errors_pct=(wrong*100/(len(SEEDS)*labels)).round(3).tolist(),
            hits_by_block=all_hits[i].sum(2).mean(0).round(4).tolist(),
            fit_ms=round(float(duration[i,0]/1e6),5),
            predict_ms=round(float(duration[i,1]/1e6),5),
            fit_ms_all=(cpu[i,:,:,0].sum(1)/1e6).round(5).tolist())
    def frontier(modes):
        ix = sorted([methods.index(m) for m in modes],key=lambda i:(duration[i,0],misses[i]))
        best = N*len(SEEDS)+1
        efficient = []
        for i in ix:
            if misses[i]<best:
                efficient.append(methods[i])
                best = misses[i]
        table = {}
        for target in (90,94,95):
            eligible = [methods[i] for i in ix if 100*(N*len(SEEDS)-misses[i])>=target*N*len(SEEDS)]
            table[str(target)] = eligible[0] if eligible else None
        return dict(pareto=efficient,minimum_cpu_by_target=table)
    masks = dict(binary=[m for m in methods if not m.startswith('gray')],
                 binary_bp=[m for m in methods if m.startswith('cold')],
                 binary_gate=[m for m in methods if m.startswith('gate')],
                 grayscale=[m for m in methods if m.startswith('gray')])
    if auxiliary:
        masks = dict(grayscale=methods)
        test,base = ('pair','pair_raw4','pair_bal4'),('linear','random','pair_random','cold64','cold128')
    else:
        test,base = ('gate','gate4','gate8'),('linear','random','cold16','cold32','cold64','cold128')
    contrasts = {}
    for a in test:
        for b in base:
            i,j = methods.index(a),methods.index(b)
            diff = (score[j]-score[i]).sum(0)
            advantage = diff/len(SEEDS)
            block = diff.sum(1)/(len(SEEDS)*by_class.sum(1))
            contrasts[a+' minus '+b] = dict(
                mean_pp=round(float(100*advantage.sum()/N),4),
                wins_ties_losses=[int((block>0).sum()),int((block==0).sum()),int((block<0).sum())],
                block_pp=(100*block).round(4).tolist(),
                class_pp=(100*advantage.sum(0)/labels).round(4).tolist())
    return json.dumps(dict(rows=N,classes=labels.tolist(),splits=shape,models=len(rows),
                           input_sha256=sha(DATA.data.astype('u1').tobytes()+y.tobytes()),
                           methods=summary,efficiency={k:frontier(v) for k,v in masks.items()},
                           paired=contrasts),indent=2,sort_keys=True)+'\n'


def write(path):
    path.mkdir(exist_ok=True,parents=True)
    rows = list(trial())
    with (path/'runs.csv').open('w') as fd:
        w = csv.writer(fd,lineterminator='\n')
        w.writerow(COLUMNS)
        w.writerows(rows)
    (path/'results.json').write_text(report(rows_as_text(rows)))


if __name__=='__main__':
    if '--verify' in sys.argv or '--replay' in sys.argv:
        with (HERE/'runs.csv').open() as fd:
            rows = list(csv.DictReader(fd))
        assert report(rows)==(HERE/'results.json').read_text()
        if '--replay' in sys.argv:
            compare(rows,trial())
        print('OK',len(rows),'fits')
    else:
        write(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
