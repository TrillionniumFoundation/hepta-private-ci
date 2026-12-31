"""Condition only after the frozen prediction record has been checked against its original digest."""
import struct

def split(data,scores,base,parts):
    from run import metrics
    from inputs import names
    assert base[:4]==b'COL1'
    pairs=set()
    seen=set()
    keys=set()
    for depth,history,label,n in struct.iter_unpack('<B Q B I',memoryview(base)[4:]):
        assert n>0
        if depth==8:
            h=history.to_bytes(8,'big')
            keys.add(h)
            pairs.add(h+bytes((label,)))
    # For the ninth byte of an event the exact model key is legal when depth=8.
    # Keep artificial joins and shorter histories separate. Record before the write.
    bins={name:[] for name in ('short','join','base_match','stream_match','new_transition','new_context')}
    starts={part['t'] for part in parts}
    for j in range(len(data)):
        if j in starts:start=j
        if not j or (j-1)%64+1<8:
            bins['short'].append(j)
            continue
        key=data[j-8:j]
        event=data[j-8:j+1]
        assert len(event)==9
        if j-start<8:tag='join'
        elif event in pairs:tag='base_match'
        elif event in seen:tag='stream_match'
        elif key in keys:tag='new_transition'
        else:tag='new_context'
        bins[tag].append(j)
        keys.add(key)
        seen.add(event)
    assert sum(map(len,bins.values()))==len(data)
    assert len(bins['short'])==len(data)*7//64+1
    result={}
    for tag,idx in bins.items():
        result[tag]={names[j]:metrics(scores[idx,j]) for j in (7,8,9,17)} if idx else {}
    for j in (7,8,9,17):
        totals=metrics(scores[:,j])
        for k in ('sum_nll','sum_brier','hits'):
            assert abs(sum(z[names[j]][k] for z in result.values() if z)-totals[k])<1e-7
    return result
