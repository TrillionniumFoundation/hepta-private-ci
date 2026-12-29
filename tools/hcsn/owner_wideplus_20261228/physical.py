"""One read-only streaming pass over physical parent tensors including the edited first drive."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from pack import REPO, SIZES, formulate
from archive import read, physical
from lineage import heads_after
from oracle import require


def inspect(models,supplement):
    path=REPO/'tools/hcsn/standalone_20261228/hcsn.py'
    read(path,'796132ef38a80d634d50743b3d11c065025ecd4fb1a9247b48b599885147098c')
    spec=importlib.util.spec_from_file_location('physical_check',path)
    stem=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stem)
    results={}
    for name,(d,n) in SIZES.items():
        _,ctx,_=formulate(name,models)
        ev=ctx['evidence']
        model=stem.Model(models,supplement,name,'first')
        require((model.width,model.layers)==(d,n),'shape')
        base=sha256()
        body=sha256()
        heads=[]
        count=0
        for tensor in model.tensors:
            data=memoryview(model.tensor(tensor)).cast('B')
            base.update(data)
            if tensor.startswith('heads.'):
                heads.append(bytes(data))
            else:
                require(not heads,'tail')
                body.update(data)
            count+=len(data)
        require(model.modified=={'blocks.0.drive.weight'} and count==ctx['WEIGHT_BYTES'] and
                len(model.used)==8*n+16 and len(heads)==14,'coverage')
        head=b''.join(heads)
        require(head==physical(models,name) and sha256(head).hexdigest()==ev['head'] and
                base.hexdigest()==ev['weights'],'physical read')
        row=dict(elements=count//4,physical_weight_bytes=count,trunk=body.hexdigest(),
                 tensors=len(model.used),head=ev['head'],weights=base.hexdigest())
        if name=='0.1B':
            new,patch=heads_after(head,1)
            changed=[j for j in range(0,len(head),4) if head[j:j+4]!=new[j:j+4]]
            require(changed==[8*1025*4+4*i for i in range(1024)]+[8*1025*4+16*1024],'change support')
            body.update(new)
            require(body.hexdigest()==ev['second'] and sha256(patch).hexdigest()==ev['patch'],'actual patch')
            row.update(child=body.hexdigest(),patch=ev['patch'],changed=len(changed),stable_bytes=count-len(patch))
        results[name]=row
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('models',type=Path)
    p.add_argument('supplement',type=Path)
    args=p.parse_args()
    print(json.dumps(inspect(args.models,args.supplement),indent=2))
