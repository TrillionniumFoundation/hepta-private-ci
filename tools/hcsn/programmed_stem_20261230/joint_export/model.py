"""Load the edited 1B payloads without importing any authoring or scoring program."""
import argparse,hashlib,base64,zlib,json,sys
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_portable')]
import kernels as K
from restore import Sink,write_new
from arithmetic import dense,project
check=K.check

def unpack(name,key,count):
    txt=(D/name).read_bytes()
    check(K.sha(txt)==key and txt.endswith(b'\n'),'encoded page')
    raw=zlib.decompress(base64.b64decode(txt[:-1],validate=True))
    check(8*len(raw)==count,'width')
    return np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little')

def ten(edition):
    # Keep the six-reader versions exact; recover the two shared additional spans.
    ref=json.loads((D/'TEN.json').read_bytes())
    spec=ref[edition]
    (m,b,q,inv,c),matrices=load(edition[4:])
    check(m['target']==spec['parent'],'ten parent')
    z=unpack('ten.b64',ref['encoded'],16840)
    check(K.sha(z)==ref['bits'],'ten program')
    page=b[34].ravel()
    check(not page[25248:35840].any() and not page[61464:].any(),'reserve')
    page[25248:32736]=z[:7488]
    page[61464:70816]=z[7488:]
    check(K.sha(page)==spec['page'] and K.sha(b)==spec['target'],'ten image')
    control=np.packbits(page[70328:70816],bitorder='little').tobytes()
    check(K.sha(control)==spec['code'],'controller')
    m.update(edition=edition,target=spec['target'],parent_target=spec['parent'],adapter='direct-bank-10')
    matrices['blocks.34.out.weight']=spec['matrix']
    return (m,b,q,inv,c),matrices

def load(edition):
    if edition in ('ten_parent','ten_linked'):return ten(edition)
    ref=json.loads((D/'MODEL.json').read_bytes())
    check(edition in ('parent','linked') and ref['banks']==[29,33,34,35,36,37],'edition')
    m,b,q,inv,c=K.load('10')
    check(K.MANIFEST['10']==ref['seed'] and K.sha(b)==ref['base'],'base')
    b[ref['banks']]=unpack('parent.b64',ref['encoded'],6*71680).reshape(6,2560,28)
    check(K.sha(b)==ref['parent'],'parent')
    before=b[34].copy()
    matrices=dict(ref['matrices'])
    if edition=='linked':
        b[34].ravel()[44336:50336]=unpack('next.b64',ref['delta'],6000)
        check(int((before!=b[34]).sum())==ref['changed'],'patch count')
        matrices['34']=ref['replacement']
    check(K.sha(b)==ref[edition],'target')
    # Old geometry and program identities are parent provenance only.
    meta={k:m[k] for k in ('authority','basis','config','geometry','gpu','order')}
    meta.update(schema='hepta.research.programmed-stem.bank-overlay.v1',target=K.sha(b),
                seed_manifest=ref['seed'],parent_target=ref['parent'] if edition=='linked' else ref['base'],
                base_version=m['version'],edition=edition,adapter='direct-bank-6')
    check(meta['authority']=='DENY_ALL','authority')
    return (meta,b,q,inv,c),{'blocks.'+i+'.out.weight':s for i,s in matrices.items()}

def probe(edition,full=False,output=None):
    obj,matrices=load(edition)
    b=obj[1]
    w,v=project(obj,None,34)
    check(K.sha(w)==matrices['blocks.34.out.weight'],'matrix')
    if full:
        rows=np.arange(64*20)
        tag=rows//20
        sample=128*rows+(53*tag+31*(rows%20)+97)%128
        ids=np.r_[34*2560+np.arange(2560),sample[tag!=34]].astype('<i8')
        check(len(np.unique(ids))==3820,'probe count')
        y=dense(obj,None,ids)
    else:
        y=v
        ids=np.arange(2560,dtype='<i8')+34*2560
    ok=ids<38*2560
    field=(y[:2560]>0).astype('u1')
    errors=int(((y[ok]>0)!=b.reshape(-1,28)[ids[ok]]).sum())
    low=float(abs(y[ok]).min())
    high=float(abs(y[~ok]).max(initial=0))
    check(low>.9 and high<.01 and not errors,'forward')
    if output is not None:write_new(output,field.tobytes())
    return dict(edition=edition,full=full,matrix=K.sha(w),target=K.sha(b),read=K.sha(field),temporal=K.sha(field.ravel()[44336:50336]),
                valid=int(ok.sum()),invalid=int((~ok).sum()),errors=errors,words=len(field),minimum=low,peak=high,
                scores=K.sha(y),ids=K.sha(ids))

def export(edition,folder=None,original=None):
    obj,matrices=load(edition)
    sink=Sink(folder)
    base=None
    if original is not None:
        raw=(original/'manifest.json').read_bytes()
        check(K.sha(raw)==K.MANIFEST['10'],'reference manifest')
        base={v['name']:v for v in json.loads(raw)['tensors']}
    entries=[]
    patches=set()
    for name,shape,owner,pages in K.tensors(obj,K.Portable()):
        sha=hashlib.sha256()
        recs=[]
        n=nz=0
        for page in pages:
            a=np.ascontiguousarray(page,dtype='<f4').ravel()
            check(0<len(a)<=2560*128 and np.isfinite(a).all(),'bad page')
            recs.append(sink.append(a,n))
            sha.update(a)
            n+=len(a)
            nz+=int(np.count_nonzero(a))
        check(n==np.prod(shape),'elements')
        entry=dict(name=name,shape=list(shape),owner=owner,category='parameter',assignment='typed_dense_direct_v1',
                   dtype='<f4',numel=n,nonzero=nz,payload_sha256=sha.hexdigest(),chunks=recs)
        if name in matrices:
            check(sha.hexdigest()==matrices[name],'changed weight')
            patches.add(name)
        elif base is not None:check(entry==base[name],'unexpected edit')
        entries.append(entry)
    total=sum(t['numel'] for t in entries)
    check(total==996692508 and len(entries)==320 and patches==set(matrices),'incomplete')
    counts=dict(buffer_scalars=0,chunks=sink.chunks,materialized_scalars=total,nonzero_buffer_scalars=0,
                nonzero_parameter_scalars=sum(t['nonzero'] for t in entries),
                parameter_scalars=total,physical_bytes=sink.bytes)
    manifest=dict(schema='hepta.hcsn.foundation.chunked-parameters.v2',format='npy-v1-f32le',
                  max_chunk_bytes=4*2560*128+128,metadata=obj[0],tensors=entries,counts=counts)
    raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode()
    if folder is not None:
        # Publish the index only after all saved NPY files have been read back.
        for entry in entries:
            dig=hashlib.sha256()
            for chunk in entry['chunks']:
                p=folder/chunk['file']
                check(p.is_file() and not p.is_symlink() and K.sha(p.read_bytes())==chunk['sha256'],'readback')
                a=np.load(p,allow_pickle=False)
                check(a.shape==(chunk['count'],) and a.dtype==np.dtype('<f4'),'shape')
                dig.update(a)
            check(dig.hexdigest()==entry['payload_sha256'],'serialized tensor')
        write_new(folder/'manifest.json',raw)
    return dict(edition=edition,manifest=K.sha(raw),target=obj[0]['target'],tensors=len(entries),counts=counts,
                compared_unchanged=314 if base is not None else 0,changed=sorted(patches),on_disk=folder is not None,
                distinct_chunks=len(sink.saved),unique_bytes=sink.unique_bytes)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('edition',choices=['parent','linked','ten_parent','ten_linked'])
    ap.add_argument('mode',choices=['probe','dense','export'])
    ap.add_argument('--output',type=Path)
    ap.add_argument('--original',type=Path)
    arg=ap.parse_args()
    if arg.mode=='export':
        report=export(arg.edition,arg.output,arg.original)
    else:
        check(arg.original is None,'--original only for export')
        report=probe(arg.edition,arg.mode=='dense',arg.output)
    print(json.dumps(report,sort_keys=True,indent=1))
