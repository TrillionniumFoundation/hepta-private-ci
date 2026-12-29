"""Fixed 40-row readout with reversible support writes and native HIA distances."""
import ctypes as ct
import json, tempfile
import numpy as np
from pathlib import Path
from .front import HERE,Q,need,digest,index,load,project,save,smoothing,neighbours
from .edit import PINS

SIZE=256*8
TAGS=['raw','smooth','original',*PINS]


class Reader:
    def __init__(self,directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source=(HERE/'distance_v2.hepta').read_bytes()
        path=Path(directory)/'distance.so'
        core=build_core(assemble_program(source),path,backend='native',kind='shared',
                        foreign_buffer_exports=(('squared_distance',SIZE),))
        need(core['ok'] and digest(path.read_bytes())==core['artifact_sha256']
             =='8b193eb71ddf16b1abacc210e54a1dd88ed590c17a0c7f527ba1e4f36d1de148','HIA image')
        self.info={k:core[k] for k in ('core_sha256','implementation_sha256','artifact_sha256','machine_text_bytes')}
        self.info['source']=digest(source)
        self.owner=ct.CDLL(str(path))
        self.run=self.owner.squared_distance
        self.run.argtypes=(ct.c_void_p,ct.c_uint64)*3
        self.run.restype=ct.c_uint32
        self.value=ct.c_uint64()
        self.n=0
        self.selftest()

    def call(self,x,y,n=SIZE,m=SIZE,k=8):
        self.value.value=(1<<63)
        rc=self.run(x.ctypes.data,n,y.ctypes.data,m,ct.byref(self.value),k)
        return rc,self.value.value

    def selftest(self):
        x=np.full(256,Q*12,dtype='<i8')
        y=np.zeros_like(x)
        need(self.call(x,y)==(0,256*(12*Q)**2),'full span')
        need(self.call(x,x)==(0,0),'zero span')
        for sizes in [(SIZE-1,SIZE,8),(SIZE,SIZE-1,8),(SIZE,SIZE,7)]:
            need(self.call(x,y,*sizes)==(1,1<<63),'invalid length')
        x[-1]+=1
        need(self.call(x,y)==self.call(y,x)==(1,1<<63),'invalid endpoint')

    def distances(self,x,rows):
        need(rows.shape[1]==x.size==256 and x.dtype==rows.dtype==np.dtype('<i8')
             and x.flags.c_contiguous and rows.flags.c_contiguous,'ABI')
        result=np.empty(len(rows),dtype='<i8')
        for j,y in enumerate(rows):
            rc,d=self.call(x,y)
            need(rc==0 and d<1<<56,'bounded')
            result[j]=d
        expected=np.sum((x-rows)**2,axis=1)
        need(np.array_equal(result,expected),'integer square distance')
        self.n+=len(rows)
        return result


def slots():
    info=index()
    support=np.array([i for i,r in enumerate(info) if r[-1]=='support'],dtype=int)
    test=np.array([i for i,r in enumerate(info) if r[-1]!='support'],dtype=int)
    need(len(support)==240 and len(test)==360 and not set(support)&set(test),'split')
    return info,support,test


def install(features,folder,name,reader):
    info,support,test=slots()
    need(features.shape==(600,256) and 0<=features.min()<=features.max()<=2*Q,'range')
    groups=np.array([info[i][4]*4+info[i][3] for i in support])
    need(np.all(np.bincount(groups)==6),'table')
    anchors=np.ascontiguousarray(6*features[test])
    W=np.zeros((40,256),dtype='<i8')
    rounds=[]
    for t in range(6):
        for i,j in zip(support[t::6],groups[t::6],strict=True):
            W[j]+=features[i]
        rounds.append(digest(W.data))
    file=folder/(name+'.rows')
    with file.open('xb') as f:
        f.write(W.tobytes())
        f.flush()
    table=np.fromfile(file,dtype='<i8').reshape((40,256))
    need(np.array_equal(W,table),'row readback')
    before=reader.n
    scores=np.stack([reader.distances(x,table) for x in anchors])
    predicted=(scores.argmin(axis=1)//4).tolist()
    maincalls=reader.n-before
    # Omit each support in isolation. Only that prototype is reweighted.
    # Its 5-shot centroid is rounded back onto the six-shot sum grid.
    changes=0
    for i,j in zip(support,groups,strict=True):
        others=np.arange(40)!=j
        backup=table[j].copy()
        table[j]=((backup-features[i])*6+2)//5
        need(np.array_equal(table[others],W[others]),'protected weights')
        q=(i*137+17)%len(test)
        replay=reader.distances(anchors[q],table)
        need(np.array_equal(replay[others],scores[q,others]),'protected readouts')
        changes+=int(replay[j]!=scores[q,j])
        table[j]=backup
        need(np.array_equal(reader.distances(anchors[q],table),scores[q]),'full restoration')
    need(digest(table.data)==rounds[-1],'rollback')
    for i,j in zip(support[::-1],groups[::-1],strict=True):
        table[j]-=features[i]
    need(not table.any(),'return to origin')
    proof=dict(encoded=digest(features.data),rounds=rounds,centroid_bytes=W.nbytes,
               distances=digest(scores.data),native_primary=maincalls,diagnostic=reader.n-before-maincalls,
               isolated_edits=len(support),different_targets=changes,other_rows_checked=len(support)*39)
    return predicted,proof


def predict(folder):
    info,support,test=slots()
    raw=load(folder)
    labels=np.full(len(info),-1,dtype=int)
    for i in support:
        labels[i]=info[i][4]
    predictions=neighbours(raw,support,test,labels)
    native={}
    with tempfile.TemporaryDirectory() as tmp:
        reader=Reader(tmp)
        for tag in TAGS:
            if tag=='raw':
                pair=np.concatenate([raw,raw],axis=-1)
            elif tag=='smooth':
                pair=smoothing(raw)
            else:
                p=folder/tag
                meta=json.loads((p/'MODEL.json').read_bytes())
                pair=np.load(p/'codes.npy',allow_pickle=False)
                size='0.1B' if tag=='original' else tag
                need(meta['front']==digest(raw.data) and meta['output']==digest(pair.data)
                     and meta['base']==PINS[size][2] and meta['label']==tag
                     and (tag=='original')==(meta['base']==meta['actual']),'stream')
            predictions[tag],native[tag]=install(project(pair),folder,tag,reader)
        obj=dict(order=test.tolist(),implementation=digest(Path(__file__).read_bytes()),native=native,
                 predictions=predictions,hia=reader.info,valid_calls=reader.n)
    save(folder/'PREDICTIONS.json',obj)
