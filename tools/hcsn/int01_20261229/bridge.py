"""Read-only check of the raw little-endian HCSN byte stream and typed Cell interface offsets."""
from hashlib import sha256
from pathlib import Path
from importlib.util import module_from_spec,spec_from_file_location
import json
import argparse
import struct

SIZES={'0.1B':(1024,24),'0.5B':(2048,30),'1B':(2560,38)}
HEADS=('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN')
SLOTS=('PERC','MEM','PRED','CTRL','ACT','VERIFY','LEARN')
SOURCE_SHA='796132ef38a80d634d50743b3d11c065025ecd4fb1a9247b48b599885147098c'
NATIVE_SHA='8ac8cccb7a887bba321080165fdfd02577a3146add1bca9b994ebbe5849d367b'


def need(ok,why):
    if not ok:
        raise ValueError(why)


def layout(d,n):
    body=4*(33*d+4*n*d*(d+1))
    head=16*(d+1)
    offsets={k:body+i*head for i,k in enumerate(HEADS)}
    w=offsets['PRED']
    b=w+16*d
    whole=body+7*head
    need(w+4*d<b and b+4<offsets['CTRL'],'disjoint')
    return dict(model_bytes=whole,body_bytes=body,head_bytes=head,heads_start=offsets,
                pred_row0_start=w,pred_row0_end=w+4*d,pred_bias0_start=b,pred_bias0_end=b+4,
                state_f32=2*d*n,input_q24=32,scores_q24=28,owner_drive_q24=8,owner_prediction_q24=8)


def checked_source(repo):
    src=repo/'tools/hcsn/standalone_20261228/hcsn.py'
    need(sha256(src.read_bytes()).hexdigest()==SOURCE_SHA,'pinned loader')
    spec=spec_from_file_location('hcsn_physical',src)
    module=module_from_spec(spec)
    spec.loader.exec_module(module)
    native=(repo/'research/hcsn_owner_tick_20261228/native.json').read_bytes()
    need(sha256(native).hexdigest()==NATIVE_SHA,'native edit receipt')
    need(module.HEADS==HEADS,'role order')
    return module,json.loads(native)['results']


def schema(d,n):
    for k,a,b in [('input_projection',d,32)]+[
        (f'blocks.{i}.{name}',d,d) for i in range(n) for name in ('drive','time','gate','out')
    ]+[('heads.'+name,4,d) for name in HEADS]:
        yield k+'.weight',(a,b)
        yield k+'.bias',(a,)


def bind(prefix,heads,span,d,record,patch):
    need(len(patch)==record['bytes']==4*(d+1),'patch extent')
    need(sha256(patch).hexdigest()==record['patch'],'patch identity')
    need(struct.unpack('<f',patch[-4:])[0]==record['bias'],'bias')
    w=span['pred_row0_start']-span['body_bytes']
    b=span['pred_bias0_start']-span['body_bytes']
    next_heads=heads[:w]+patch[:-4]+heads[w+4*d:b]+patch[-4:]+heads[b+4:]
    need(len(next_heads)==len(heads)==7*span['head_bytes'],'seven heads')
    changed=[i for i in range(0,len(heads),4) if heads[i:i+4]!=next_heads[i:i+4]]
    need(len(changed)==record['changed'] and all(w<=i<w+4*d or i==b for i in changed),'row scope')
    body=prefix.copy()
    body.update(next_heads)
    need(body.hexdigest()==record['weight_sha256'],'changed weights')
    return dict(successes=record['successes'],changed_f32=len(changed),weights_sha256=body.hexdigest(),
                patch_sha256=record['patch'],seven_heads_sha256=sha256(next_heads).hexdigest())


def scan(model,expected,patches):
    d,n=SIZES[model.size]
    fields=list(schema(d,n))
    need((model.width,model.layers)==(d,n) and list(model.tensors)==[k for k,_ in fields]
         and len(fields)==expected['tensors'],'model metadata')
    span=layout(d,n)
    offset=0
    prefix=sha256()
    heads=bytearray()
    for key,shape in fields:
        data=model.tensor(key)
        need(data.dtype.str=='<f4' and data.shape==shape and data.flags.c_contiguous,key)
        if key.startswith('heads.'):
            if key.endswith('.weight'):
                need(offset==span['heads_start'][key.split('.')[1]],'order')
            heads.extend(data.tobytes())
        else:
            prefix.update(data.data)
        offset+=data.nbytes
        del data
    need(offset==span['model_bytes'],'all bytes')
    full=prefix.copy()
    full.update(heads)
    need(full.hexdigest()==expected['base'],'frozen weight')
    rows=[]
    for i,row in enumerate(expected['rows']):
        need(i==row['successes'],'choice order')
        raw=(patches/f'{model.size}.s{i}.f32').read_bytes()
        rows.append(bind(prefix,heads,span,d,row,raw))
    need(len({r['seven_heads_sha256'] for r in rows})==5,'candidate identities')
    return dict(size=model.size,**span,tensors=len(fields),base_sha256=full.hexdigest(),
                frozen_body_sha256=prefix.hexdigest(),seven_heads_sha256=sha256(heads).hexdigest(),
                candidates=rows)


def scan_all(repo,models,edits,patches):
    module,cases=checked_source(repo)
    need([m['size'] for m in cases]==list(SIZES),'manifest sizes')
    return dict(sources={'loader':SOURCE_SHA,'native':NATIVE_SHA},physical=list(HEADS),mixed=list(SLOTS),
                physical_index_for_mixed=[HEADS.index(role) for role in SLOTS],
                results=[scan(module.Model(models,edits,m['size'],'first'),m,patches) for m in cases])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ('repo','models','edits','patches'):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    print(json.dumps(scan_all(args.repo,args.models,args.edits,args.patches),indent=2))
