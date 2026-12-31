"""Host-only reference compiled from pre-existing HIA-parity control signals."""
from pathlib import Path
import hashlib,json
from dish_compile import wire
from pizza_panel_wire import consume,unpack
def sha(s):return hashlib.sha256(s.encode('ascii')).hexdigest()
def reference(d,guard=False):
    spec=wire(d)
    signs=unpack(spec)
    names='COUNT SIZE TOPPING STYLE AMOUNT DRINK PACK VOLUME OMIT'.split()
    good={}
    votes={0:0}
    if guard:
        meta=json.loads((d/'pizza_wordgate_check.json').read_bytes())
        book=json.loads((d/'pizza_wordgate.json').read_bytes())
        votes=dict(book['rows'])
        accepted=bytearray()
    traces=[]
    steps=0
    for name in ('parent','edited','undo','wrong'):
        arm=spec['arms'][name]
        for i,x in enumerate(arm['events']):
            j=arm['epoch']*54+i
            assert j==len(traces)
            out,signals=consume(signs,spec['inputs'][i],x)
            if guard:
                e=[1,2,4,5,6,7,8,9,10][names.index(out[0])]if out else 0
                key=0
                for c in spec['inputs'][i]['focus']:key=key*32+ord(c)-96
                if votes.get(key,0)!=e:out=None
                accepted.append(e if out else 0)
            if out:good[j]=chr(65+names.index(out[0]))+out[1]
            steps+=len(signals)
            traces.append(''.join('%d,%d,%d/'%tuple(y)for y in signals))
    n=len(traces);k=len(good)
    assert (n,k)==(216,66 if guard else 92)
    if guard:assert hashlib.sha256(accepted).hexdigest()==meta['accepted_u8']
    result={}
    for s,phase in enumerate(('ingest','resolve','interrupt','undo','read')):
        version=(1,2,2,3,3)[s]
        records=''.join('%d|%d|%s\n'%(i,version,word if version!=3 else '')for i,word in good.items())
        values=''.join('%d|%s|%s|%d|%s\n'%(i,t,good.get(i,''),version if i in good else 0,
                       good.get(i,'')if version!=3 else '')for i,t in enumerate(traces))
        taps=[2*k+16,k,k,k,0][s]
        counts=[n+taps+16*int(s==0),taps]+[k*int(s==j) for j in range(4)]+[n-k,8*(s==0),8*(s==0)]
        result[phase]=dict(counts='_'.join(map(str,counts)),state=sha(records),private_read=sha(values))
    return dict(steps=steps,records=k,phases=result)
