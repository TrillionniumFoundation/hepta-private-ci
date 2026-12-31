"""Label-free numeric wire format and a dependency-free decoder.
No TOP tree, output role or answer is in the transport.
"""
from pathlib import Path
import sys,json,base64,struct,hashlib
ROOT=Path(__file__).resolve().parent
BASE='7953f497457223bcda952192c41dc1cd0b924f0e2df9e2cdbe1417025d1703b1'
PKT='3edd91f273a04bb28985ad298a8022f22257b27c17ce7b761525f5051fe9ac75'
ACTION={1:'COUNT',2:'SIZE',4:'TOPPING',5:'STYLE',6:'AMOUNT',7:'DRINK',8:'PACK',9:'VOLUME',10:'OMIT'}
def sha(x):return hashlib.sha256(x).hexdigest()
def encode(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def check(ok):
    if not ok:raise ValueError('malformed, stale or mismatched draft')
def plain(s):
    return type(s)is str and 1<=len(s)<=8 and s.isascii()and s.isalpha()and s.islower()and s!='none'
def make(packet):
    sys.path.insert(0,str(ROOT))
    import pizza_scope
    W=pizza_scope.weights()
    check(sha(W.tobytes())==BASE)
    table=struct.pack('>512H',*[sum(int(v>0)<<(15-j)for j,v in enumerate(row))for row in W])
    inputs=[dict(text=t['text'],focus=t['focus'])for t in packet['arms']['parent']['items']]
    arms={}
    for k,r in packet['arms'].items():
        if k=='rows_only':continue
        seq=[]
        for i,t in enumerate(r['items']):
            check(t['text']==inputs[i]['text']and t['focus']==inputs[i]['focus'])
            seq.append([[e,n]for e,z,n in t['signals']])
        arms[k]=dict(epoch=r['epoch'],lex=r['weights'],events=seq)
    return dict(version=1,inputs=inputs,arms=arms,table_be=base64.b64encode(table).decode('ascii'),
        controller=BASE,source=packet['source'])
def unpack(obj):
    check(obj['version']==1 and obj['controller']==BASE and sha(encode(obj['inputs']))==obj['source'])
    words=struct.unpack('>512H',base64.b64decode(obj['table_be'],validate=True))
    rows=b''.join(struct.pack('<f',1 if z&(1<<j)else -1)for z in words for j in range(15,-1,-1))
    check(sha(rows)==BASE)
    return words
def consume(table,item,events):
    words=item['text'].split()
    mark=item['focus']
    check(plain(mark)and words.count(mark)==1 and 1<len(words)<=160)
    i=words.index(mark);state=pos=0
    signal=[];focus=None
    check(1<=len(events)<=161 and events[-1]==[15,0])
    for j,pair in enumerate(events):
        check(type(pair)is list and len(pair)==2 and all(type(v)is int for v in pair))
        e,n=pair
        if j+1<len(events):check(0<=e<14 and 0<n<=160)
        z=table[16*state+e]
        state=z>>11;op=(z>>8)&7
        check(op in (1,2,3,4,5,6)and (op==4)==(j+1==len(events)))
        if pos<=i<pos+n:focus=(e,j,z)
        pos+=n;signal.append([e,z,n])
    check(pos==len(words)and focus is not None and state==30)
    e,j,z=focus
    if e not in ACTION or (z>>8)&7 not in (2,3,5,6):return None,signal
    if e==10:
        # For the approved fixed focus grammar an omission is followed immediately by a NOT wrapper.
        if j+1>=len(signal)or not(signal[j+1][1]&1):return None,signal
    elif (z>>4)&15!=e:return None,signal
    return [ACTION[e],mark.upper()],signal
def load(path,pin):
    b=Path(path).read_bytes()
    check(sha(b)==pin)
    return json.loads(b)
def verify(d):
    packet=load(d/'packet.json',PKT)
    wire=make(packet);table=unpack(wire)
    n=0
    for k,arm in wire['arms'].items():
        for i,events in enumerate(arm['events']):
            y,s=consume(table,wire['inputs'][i],events)
            x=packet['arms'][k]['items'][i]
            check(s==x['signals']and y==x['output'])
            n+=1
    broken=0
    item=wire['inputs'][0]
    seq=wire['arms']['parent']['events'][0]
    for bad in [seq[:-1],seq+[[15,0]],[[19,1]]+seq[1:],[[True,1]]+seq[1:],[[0,160]]+seq[1:]]:
        try:consume(table,item,bad)
        except ValueError:broken+=1
    check(broken==5)
    b=encode(wire)
    with (d/'mobile_blind.json').open('xb')as f:f.write(b)
    print(sha(b),len(b),n,broken)
if __name__=='__main__':verify(Path(sys.argv[1]))
