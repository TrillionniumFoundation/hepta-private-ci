"""Independent final scalar inference and persisted wire audit; never fits."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_hash(value):
    value = np.asarray(value,dtype='<f8',order='C')
    return hashlib.sha256(json.dumps(list(value.shape)).encode()+value.tobytes()).hexdigest()


def evaluate(x,y,b):
    n,k = x.shape
    v = b.shape[1]
    probabilities, losses, correct = [],[],0
    for row,label in zip(x,y):
        scores = [math.fsum(float(row[j])*float(b[j,c]) for j in range(k)) for c in range(v)]
        peak = max(scores)
        terms = [math.exp(s-peak) for s in scores]
        normalizer = math.fsum(terms)
        probabilities.append([t/normalizer for t in terms])
        losses.append(peak+math.log(normalizer)-scores[int(label)])
        correct += int(max(range(v),key=lambda c:scores[c])==int(label))
    q = np.asarray(probabilities,dtype=np.float64)
    return q,{'rows':n,'correct':correct,'mean_nll':math.fsum(losses)/n}


def gradient(x,y,b,q):
    n,k = x.shape
    return np.asarray([[math.fsum(float(x[i,j])*(float(q[i,c])-int(y[i]==c)) for i in range(n))/n
                        +float(b[j,c])/n for c in range(b.shape[1])] for j in range(k)])


def unframe(path):
    raw = path.read_bytes()
    length = struct.unpack('<I',raw[:4])[0]
    if length>65536 or 4+length>len(raw) or (len(raw)-4-length)%8:
        raise ValueError('bounded frame lengths')
    return json.loads(raw[4:4+length]),np.frombuffer(raw[4+length:],dtype='<f8'),len(raw)


def verify(root):
    root = Path(root)
    run = root/'first_run'
    result = json.loads((run/'result.json').read_text())
    if sha(run/'result.json')!='363d69ac476b0f7e77a0987e20a9036879fb9916e6cee5965334d895948cc056':
        raise ValueError('actual first successful result identity')
    data_path = root/'input/frozen_data.npz'
    if sha(data_path)!='96fd374d610fe583b67dd76c5f95d68771933feb4d67f9719262c1d2fe4896a3':
        raise ValueError('frozen data identity')
    with np.load(data_path,allow_pickle=False) as data:
        x = data['train_gates'].astype('<f8')/2**24
        test_x = data['test_gates'].astype('<f8')/2**24
        y,test_y,ids = data['train_labels'].copy(),data['test_labels'].copy(),data['train_ids'].copy()
    dataset_hash = hashlib.sha256(json.dumps([1347,8,10]).encode())
    for value in (x,y.astype('<i8'),np.ones(1347,dtype='<i8'),ids.astype('<i8')):
        dataset_hash.update(value.tobytes())
    if dataset_hash.hexdigest()!=result['training_data_identity']:
        raise ValueError('raw training dataset identity')
    report = {'schema':'hepta.logit-scalar-saved-and-wire-readback.v1','new_fits':0,'result_sha256':sha(run/'result.json'),
              'scalar_arithmetic':'Python math.fsum/exp/log, no optimizer/core imports','paths':{},'checks':[]}
    def close(name,actual,expected,tolerance=1e-11):
        error = abs(float(actual)-float(expected))
        report['checks'].append({'name':name,'absolute_error':error,'tolerance':tolerance,'passed':error<=tolerance})
        if error>tolerance:
            raise ValueError(name)
    for name in ('central','logical_shards'):
        bpath = run/name/'B.npy'
        if sha(bpath)!=result['paths'][name]['saved_B_sha256']:
            raise ValueError('saved B identity')
        b = np.load(bpath,allow_pickle=False)
        if b.shape!=(8,10) or b.dtype.str!='<f8' or not np.isfinite(b).all():
            raise ValueError('saved B domain')
        train_q,train = evaluate(x,y,b)
        test_q,test = evaluate(test_x,test_y,b)
        g = gradient(x,y,b,train_q)
        objective = train['mean_nll']+math.fsum(float(z)**2 for z in b.ravel())/(2*len(y))
        norm = math.sqrt(math.fsum(float(z)**2 for z in g.ravel()))
        value = {'saved_B_sha256':sha(bpath),'objective':objective,'gradient_frobenius':norm,'train':train,'test':test}
        expected = result['paths'][name]['readback']
        close(name+'/objective',objective,expected['objective'])
        close(name+'/gradient',norm,expected['independent_gradient_frobenius'])
        with np.load(run/name/'probabilities.npz',allow_pickle=False) as saved:
            for split,q,metrics in (('train',train_q,train),('test',test_q,test)):
                close(name+'/'+split+'/probabilities',np.max(np.abs(q-saved[split])),0)
                close(name+'/'+split+'/correct',metrics['correct'],expected[split]['correct'],0)
                close(name+'/'+split+'/nll',metrics['mean_nll'],expected[split]['mean_nll'])
        report['paths'][name] = value
    messages = run/'logical_shards/messages'
    totals = {'input_bytes':0,'request_bytes':0,'reply_bytes':0,'raw_numeric_reply_bytes':0,'queries':14,'shard_evaluations':28}
    groups = [(0,337),(337,1347)]
    for shard,(a,b) in enumerate(groups):
        path = messages/('input_%02d.npz'%shard)
        totals['input_bytes'] += path.stat().st_size
        with np.load(path,allow_pickle=False) as saved:
            if (not np.array_equal(saved['ids'],ids[a:b]) or not np.array_equal(saved['x'],x[a:b])
                    or not np.array_equal(saved['y'],y[a:b]) or not np.all(saved['w']==1) or int(saved['classes'])!=10):
                raise ValueError('actual serialized shard input coverage')
    if len(list(messages.glob('*.request.bin')))!=28 or len(list(messages.glob('*.reply.bin')))!=28:
        raise ValueError('exact persisted message count')
    for query in range(1,15):
        row = result['communication_including_final_hvp']['rounds'][query-1]
        parents = []
        for shard,(a,b) in enumerate(groups):
            stem = 'q%03d_s%02d'%(query,shard)
            request,values,request_bytes = unframe(messages/(stem+'.request.bin'))
            reply,statistics,reply_bytes = unframe(messages/(stem+'.reply.bin'))
            binding = request['binding']
            mode = binding['mode']
            direction = values[80:].reshape(8,10) if mode=='hvp' else None
            expected = {'schema':'hepta.logit.raw-statistic.v1','dataset':dataset_hash.hexdigest(),
                        'protocol':result['protocol_sha256'],'shard':shard,'ids':ids[a:b].tolist(),
                        'shape':[8,10],'parent':array_hash(values[:80].reshape(8,10)),'mode':row['mode'],
                        'direction':None if direction is None else array_hash(direction)}
            if request!={'kind':'request','binding':expected} or reply!={'kind':'reply','binding':expected}:
                raise ValueError('exact request/reply/parent/data/coverage binding')
            if len(values)!=(160 if mode=='hvp' else 80) or expected['parent']!=row['parent']:
                raise ValueError('typed request count/round parent')
            if len(statistics)!={'loss':2,'hessian':6482,'hvp':162}[mode] or statistics[0]!=(b-a):
                raise ValueError('typed raw statistic size/mass')
            if not np.isfinite(values).all() or not np.isfinite(statistics).all():
                raise ValueError('finite wire values')
            parents.append(values[:80].copy())
            totals['request_bytes'] += request_bytes
            totals['reply_bytes'] += reply_bytes
            totals['raw_numeric_reply_bytes'] += statistics.nbytes
        if not np.array_equal(parents[0],parents[1]):
            raise ValueError('workers received different parent bytes')
    for key,value in totals.items():
        close('wire/'+key,value,result['communication_including_final_hvp'][key],0)
    totals['total_serialized_bytes'] = totals['input_bytes']+totals['request_bytes']+totals['reply_bytes']
    report['wire'] = totals
    report['wire_scope'] = 'actual persisted in-process serialization; physical network bytes not measured'
    report['passed'] = all(row['passed'] for row in report['checks'])
    return report


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('payload',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    arguments = parser.parse_args()
    if arguments.output.exists():
        raise FileExistsError(arguments.output)
    report = verify(arguments.payload)
    arguments.output.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'passed':report['passed'],'checks':len(report['checks']),'wire':report['wire']}))
