"""Retain the frozen reader and scorer. Extend only the independent snapshot counter check."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import bench_copy as bench
inputs=bench.engine.h.inputs
original=inputs.snapshots
records=[]

def checked(work,stage,data,score,points):
    # The old join assumes <= 100352 examples even after online additions. A single
    # zero-order column for spaces in the new stream alone already exceeds this.
    np=inputs.np
    a=inputs.a
    join=a.raw_join
    def rebuild(base,change):
        arrays=[np.frombuffer(b,dtype=a.sp.ROW,offset=4)for b in (base,change)]
        first,second=[int(x['value'][x['order']==0].sum(dtype='u8'))for x in arrays]
        assert first==100352 and 0<second<=len(data)
        rows=np.concatenate(arrays)
        ids=['order','history','column']
        order=np.argsort(rows,order=ids)
        sorted_rows=rows[order]
        index=sorted_rows[ids]
        where=np.r_[0,np.flatnonzero(index[1:]!=index[:-1])+1]
        result=sorted_rows[where]
        total=np.add.reduceat(sorted_rows['value'].astype('u8'),where)
        assert 0<total.min() and total.max()<=first+second<=np.iinfo(result['value'].dtype).max
        result['value']=total
        assert np.array_equal(result['value'],total)
        assert int(result['value'][result['order']==0].sum(dtype='u8'))==first+second
        wire=b'COL1'+result.tobytes()
        intact=int(total.max())<=100352
        if intact:assert join(base,change)==wire
        records.append(dict(length=len(data),base=first,added=second,largest=int(total.max()),
                            old_join_equal=intact,digest=bench.sha(wire)))
        return wire
    a.raw_join=rebuild
    try:
        return original(work,stage,data,score,points)
    finally:
        a.raw_join=join

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    assert bench.source()=='eb45969e171743c05ad9f9bb982e8496679cb07b019a769ed427367d68d09ac7'
    inputs.snapshots=checked
    root,out=(Path(v).resolve()for v in sys.argv[1:])
    bench.main(root,out)
    bench.check(out/'legacy.json','9e064b6a0e7f8311b15e9d0d486ce5fe8f151250722503a4ced4629b8d343928')
    assert len(records)==18
    bench.run.write(out,'join.json',dict(implementation=bench.sha(Path(__file__).read_bytes()),tables=records))
