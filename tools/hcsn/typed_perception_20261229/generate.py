"""Bind frozen physical projections to a native HIA chain. Private vectors stay local."""
from pathlib import Path
import json,struct,sys,tempfile
import numpy as np
from ..spoken_digits_20261229.front import need,project,digest,load,save,DOC
from ..spoken_digits_20261229.native import slots,Reader
from ..cell_joint_hia_20261229.verify import Native,INIT
from ..spoken_drive_hia_20261229.drive import Reader as Margin
HERE=Path(__file__).resolve().parent
PINS={
    "0.1B": {
        "base": "d3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66",
        "stream": "a0f6aebc5584e6dfc89e4c23de3c7af024dab4515ffc78bb85eddfbd41129eca",
        "out": "8c59c736690e826442eddc3434be14344e1d60f0d2213da715db2d252e253694",
        "head": "0bbc87d9ed369147445386ce2b76f5ad277ee71634cb73467d71d8c223614635"
    },
    "0.5B": {
        "base": "926795d0a9d531885b2dcce9ab1598a4a5b6fe4155bc153e0a9edc6e9aee2be6",
        "stream": "e37d5c0381f4dcdf7fdad3d2a3ca958b1ee7f4b7f0136094ddd8dc01278b54a4",
        "out": "1b10b9188ec2ec31a988c48d1290c573b28f37485b0607ef6de5ffc361397232",
        "head": "85e5b405bce09198a190e7401e70680d21a4a294b3d0ce3d62ded46911c12612"
    },
    "1B": {
        "base": "63d28cdb5316bd98f942b9cd0a9619130d3e473733ea17a0f5805d1dc8364700",
        "stream": "460582ee4c9795bc4a8103e26544b4bccd129b5087468dcbe14134ce5dfe5878",
        "out": "748450f16dd2df0315bc63fa71a05bd8179d7cc813f0ef92e8b56e881d393549",
        "head": "d52190016944e5b0dc1b4be46e840cf1af71fdf842bbadd82fc687b324955d23"
    }
}
SEALED='2d7964ab4de181599bed5f6f2902ef481295799d6ddb92b91f70a03cc52610d5'
CHUNK=struct.Struct('<i8Ii')
LIMIT=1<<27


def store(path,b):
    with path.open('xb') as f:
        f.write(b)
    need(path.read_bytes()==b,'byte round trip')
    return digest(b)


def margin_reference(ds):
    best=[min(map(int,row)) for row in ds.reshape(10,4)]
    m=[min(best[:j]+best[j+1:])-v for j,v in enumerate(best)]
    return tuple((1 if t>=0 else -1)*min(LIMIT,(abs(t)+147456)//294912) for t in m)


def choose(score):
    maximum=max(score)
    return score.index(maximum) if maximum>0 else 10


def generate(folder,dest):
    dest.mkdir()
    raw=(folder/'PREDICTIONS.json').read_bytes()
    need(digest(raw)==SEALED,'published predictions')
    old=json.loads(raw)
    info,support,test=slots()
    need(old['order']==test.tolist(),'order')
    x=load(folder)
    need(digest(x.data)=='daa5429caf540a5f77d11a96fa3fa3eb7cc081e6f91ffe85013f4946bf3bc6f8','physical source')
    result={}
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        distance=Reader(root)
        margin=Margin(root)
        kernel=Native((HERE.parent/'typed_renewal_20261229/hcsn_weights.rs').read_bytes(),
            (HERE.parent/'cell_joint_hia_20261229/cell.hepta').read_bytes(),root/'roll_joint.so')
        for tag,p in PINS.items():
            out=dest/tag
            out.mkdir()
            meta=json.loads((folder/tag/'MODEL.json').read_bytes())
            pair=np.load(folder/tag/'codes.npy',allow_pickle=False)
            need(meta['label']==tag and meta['base']==p['base'] and meta['actual']==p['stream']
                and meta['front']==digest(x.data) and meta['output']==p['out']==digest(pair.data),'stream')
            table=np.fromfile(folder/(tag+'.rows'),dtype='<i8').reshape(40,256)
            prior=old['native'][tag]
            need(p['head']==digest(table.data)==prior['rounds'][-1],'original readout')
            encoded=project(pair)
            need(digest(encoded.data)==prior['encoded'],'encoding')
            derived=np.zeros_like(table)
            for t in support:
                derived[info[t][4]*4+info[t][3]]+=encoded[t]
            need(np.array_equal(derived,table),'support only')
            probes=[]
            for length in (8,16,24,32):
                z=pair.copy()
                z[:,length:]=0
                probes.append(project(z)[test])
            inputs=np.ascontiguousarray(np.stack(probes,axis=1),dtype='<u4')
            need(inputs.shape==(360,4,256) and inputs.max()<=1<<21,'observations')
            frames=bytearray()
            last=[]
            outputs={k:[] for k in ['cumulative','reset','add','direct']}
            n_saturated=0
            for seq in inputs:
                state=[INIT]*11
                total=[0]*11
                for feature in seq:
                    ds=distance.distances(6*feature.astype('<i8'),table)
                    drives=margin.drives(ds)
                    need(tuple(drives)==margin_reference(ds),'HIA margin')
                    n_saturated+=sum(abs(k)==LIMIT for k in drives)
                    score=[]
                    for j,u in enumerate(tuple(drives)+(0,)):
                        u=int(u)
                        total[j]+=u
                        state[j],v=kernel.event(u,state[j])
                        score.append(v)
                        frames+=CHUNK.pack(u,*state[j],v)
                    frames+=struct.pack('<I',choose(score))
                reset=[kernel.event(int(u),INIT)[1] for u in tuple(drives)+(0,)]
                last.append(ds)
                for k,vec in [('cumulative',score),('reset',reset),('add',total),('direct',list(drives))]:
                    outputs[k].append(choose(vec))
            final=np.stack(last)
            need(digest(final.data)==prior['distances'] and
                 (final.argmin(axis=-1)//4).tolist()==old['predictions'][tag],'sealed distance')
            need(len(frames)==1440*444,'reference wire')
            hashes=dict(inputs=store(out/'inputs.bin',inputs.tobytes()),
                reference=store(out/'reference.bin',frames),head=store(out/'head.bin',table.tobytes()),
                stream=store(out/'stream.bin',bytes.fromhex(p['stream'])),
                physical=p['stream'],source=p['out'],last=prior['distances'])
            save(out/'outputs.json',outputs)
            result[tag]=dict(**hashes,outputs=digest((out/'outputs.json').read_bytes()),
                saturated=n_saturated,drives=14400,events=1440,reset_events=360,
                original_decisions=360,distances=57600)
            print(tag,hashes['reference'],flush=True)
        need(distance.n==172800,'calls')
        report=dict(models=result,distance=distance.info,step=kernel.build,
            native_images=sorted(digest(y.read_bytes()) for y in root.glob('*.so')),
            sealed=SEALED,implementation=digest(Path(__file__).read_bytes()))
        save(dest/'NATIVE.json',report)


if __name__=='__main__':
    generate(*map(Path,sys.argv[1:]))
