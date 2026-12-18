"""Two physically separated computations on a public dataset. No private updates."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'wsp'))
from fixed import Editor, native, splits, OPS, encode, X, source, y, dump, np
from dynamic import T, scores, rebuild, owner
from hashlib import sha256
from time import perf_counter
import json
import zlib
import struct

def digest(data):
    return sha256(data).hexdigest()

def sparse(z):
    v = z.ravel()
    idx = np.flatnonzero(v)
    diff = np.diff(idx,prepend=0)
    vals = v[idx]
    assert np.max(diff)<2**32 and 0<vals.min()<=vals.max()<2**16
    # Transpose the six bytes per incidence to exploit small gaps.
    columns = [diff.astype('<u4').view('u1').reshape(-1,4),vals.astype('<u2').view('u1').reshape(-1,2)]
    packed = np.column_stack(columns).T.tobytes()
    return zlib.compress(packed,6)

def restore(p):
    raw = zlib.decompress(p)
    assert len(raw)%6==0 and len(raw) <= 6*2*T
    x = np.frombuffer(raw,'u1').reshape(6,-1)
    gaps = x[:4].T.copy().view('<u4').ravel()
    vals = x[4:].T.copy().view('<u2').ravel()
    assert len(gaps)>0 and gaps[1:].min()>0 and vals.min()>0
    ids = np.cumsum(gaps,dtype=np.int64)
    assert ids[-1] < 2*T
    z = np.zeros(2*T,dtype='i4')
    z[ids] = vals
    return z.reshape(2,T)

def node(i, filename):
    assert i in [0,1]
    _, blocks, te = next(splits(True))
    h = native()
    all_packets = bytearray()
    details = []
    for slot,rows in enumerate(blocks):
        subset = rows[(source[rows] > 2) == bool(i)]
        assert not set(owner[subset]) & set(owner[te])
        tic = perf_counter()
        ed = Editor(h)
        ed.change(subset,1)
        elapsed = perf_counter() - tic
        packet = sparse(ed.z)
        elapsed2 = perf_counter() - tic
        assert np.array_equal(restore(packet),ed.z)
        all_packets.extend(struct.pack('<BBII',i,slot,len(subset),len(packet)))
        all_packets.extend(packet)
        details.append(dict(rows=len(subset), sources=sorted(map(int,set(source[subset]))),
                            bytes=len(packet), count_time=elapsed, encode_total=elapsed2,
                            packet=digest(packet)))
    Path(filename).write_bytes(all_packets)
    return dict(id=i, runs=details, size=len(all_packets), sha256=digest(all_packets))

def read_node(i, filename, meta):
    data = Path(filename).read_bytes()
    assert meta['id']==i and digest(data)==meta['sha256']
    pos = 0
    for j,r in enumerate(meta['runs']):
        si,sj,n,length = struct.unpack_from('<BBII',data,pos)
        assert (si,sj,n,length)==(i,j,r['rows'],r['bytes'])
        pos += 10
        packet = data[pos:pos+length]
        assert digest(packet)==r['packet']
        yield (i,j),restore(packet)
        pos += length
    assert pos==len(data)

def combine(folder):
    _,blocks,te = next(splits(True))
    h = native()
    model = Editor(h)
    pack = {}
    sizes = []
    for i in range(2):
        meta = json.loads((folder/f'node{i}.json').read_text())
        for key,vector in read_node(i, folder/f'node{i}.wire',meta):
            assert key not in pack
            pack[key] = vector
        sizes.append(meta['size'])
    assert len(pack)==12
    archive = json.loads((ROOT.parent/'wsp'/'fixed_purged.json').read_text())['events']
    ref = np.load(ROOT.parent/'wsp'/'purged.npz')['direct']
    accepted = {}
    ready = {}
    generation = 0
    result = []
    duplicate = 0
    deferred = 0
    # Stage inputs until both senders and the preceding generation are present.
    def consume(seq,node_id,payload):
        nonlocal generation,duplicate,deferred
        key = (seq,node_id)
        assert np.array_equal(payload,pack[node_id,abs(OPS[seq])])
        if key in accepted:
            duplicate += 1
            return
        accepted[key] = True
        ready[key] = payload
        if seq > generation:
            deferred += 1
        while (generation,0) in ready and (generation,1) in ready:
            j = generation
            sign = 1 if OPS[j]>=0 else -1
            z = model.z.astype('i8') + sign * (ready.pop((j,0)).astype('i8') + ready.pop((j,1)))
            assert z.min()>=0 and z.max()<=len(X)
            model.z[:] = z
            m = model.fit()
            w,_,_=encode(m,j+1)
            current = [b for b in range(6) if b in OPS[:j+1] and (b==0 or -b not in OPS[:j+1])]
            truth = np.concatenate([blocks[b] for b in current])
            assert dump(m)==dump(rebuild(truth))
            assert digest(w)==archive[j][-1]
            top = scores(m,te).argmax(axis=1)
            assert np.array_equal(top,ref[j,te])
            result.append(dict(index=j,op=OPS[j],active=len(truth),correct=int(np.sum(top==y[te])),
                               model=digest(dump(m)),wire=digest(w)))
            generation += 1
    for j in (1,0,2,4,3,5,6,8,7,10,9):
        for i in [j%2,1-(j%2),j%2]:
            consume(j,i,pack[i,abs(OPS[j])])
    assert generation==11 and not ready and duplicate==11
    assert result[0]['model']==result[-1]['model']
    assert result[0]['wire']!=result[-1]['wire']
    # Availability controls fit only the kept source(s) at the largest state.
    controls=[]
    for i in range(2):
        model.z[:]=sum(pack[i,j] for j in range(6))
        m=model.fit()
        controls.append(int(np.sum(scores(m,te).argmax(axis=1)==y[te])))
    return dict(observations=result,test_rows=len(te),partial_controls=controls,duplicates=duplicate,
                out_of_order=deferred,sizes=sizes,wire_bytes=sum(sizes),dense_bytes=12*2*T*4,
                published=False)

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    v = combine(Path(sys.argv[2])) if sys.argv[1]=='join' else node(int(sys.argv[1]),sys.argv[2])
    print(json.dumps(v, indent=2, sort_keys=True))
