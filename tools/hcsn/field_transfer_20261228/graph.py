"""Standalone numerical decoder. The external index is a trust input, never a signature."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import tempfile

import numpy as np

HEADS = ('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN')
LIMIT = 64*1024*1024
TYPES = {'F64LE':'<f8','F32LE':'<f4'}
SIZES = {
    '0.1B':(1024,24,100824092,
            'bb307e26b71aea479d9a191ad026d41e551d2d4a878eb94d1ebcfff2562636ae',
            'e61422e3eba29f1780dbddf0890522f90811d876a803ded4efe75cf68edf7861'),
    '0.5B':(2048,30,503687196,
            'd28185f4e1324b7e029e47f9ee3a74fb46e6d79cef5dcabaf76d126deca7d527',
            'cb2c515250ed8705c5532109b994f1767005dc151f170ad4e851f66fe9aff8c8'),
    '1B':(2560,38,996692508,
          'e80302402571870144f07a384b2a02f950200b323f6460ea71a036df788505f9',
          'ce041e3aad76c89d3f147b5d6e5a8eb6516ce66b4389fea042097f1cd610de0e')}
EDIT = 'blocks.0.drive.weight'
SCHEMA = 'research.renewal.numeric.parts.1'
EVENT_INPUT = {
    '0.1B':'94cae7928e972975b472262bee1080ea7b4dd02b91fd1d9cb2ecf3a622966cec',
    '0.5B':'ef6df8f938e687752410b76a8268794fc963ffb5c7fdf38cefed5b45315e68c6',
    '1B':'fbeb0479ba60548c4b3460c5fea1933e6f1d335acd1b021dd6b7a3b199bfc7e0'}


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def canonical(x):
    return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,
                       allow_nan=False)+'\n').encode('ascii')


def digest(blob):
    return sha256(blob).hexdigest()


def parse(raw):
    obj = json.loads(raw)
    require(canonical(obj)==raw,'canonical JSON')
    return obj


def source_sha():
    return digest(Path(__file__).read_bytes())


def original_layout(size):
    d,n,_,_,_ = SIZES[size]
    pairs = [('input_projection',d,32)]
    for layer in range(n):
        for site in ('drive','time','gate','out'):
            pairs.append((f'blocks.{layer}.{site}',d,d))
    pairs += [('heads.'+name,4,d) for name in HEADS]
    return [(key+'.'+kind,shape) for key,b,a in pairs
            for kind,shape in [('weight',[b,a]),('bias',[b])]]


def layouts(size,mode):
    d = SIZES[size][0]
    fixed = [(k,shape) for k,shape in original_layout(size) if not k.startswith('blocks.')]
    if mode=='stem':
        groups = [('basis-clock.f64le','F64LE',[('basis',[d,d]),('clock',[d])]),
                  ('input-heads.f32le','F32LE',fixed),
                  ('first-delta.f32le','F32LE',[('first.rows',[4,d])])]
    elif mode=='event':
        groups = [('slopes.f32le','F32LE',[('MEM.scale',[1]),('LEARN.scale',[1])]),
                  ('bias.f32le','F32LE',[('PRED.intercept',[1])])]
    else:
        raise ValueError('unknown graph')
    result = []
    for position,(file,encoding,terms) in enumerate(groups):
        width = np.dtype(TYPES[encoding]).itemsize
        count = 0
        entries = []
        for name,shape in terms:
            elements = math.prod(shape)
            entries.append(dict(name=name,shape=shape,element_offset=count,
                                byte_offset=width*count,byte_length=width*elements))
            count += elements
        layout = dict(index=position,file=file,encoding=encoding,elements=count,
                      bytes=width*count,order='row-major',variables=entries)
        require(0<layout['bytes']<=LIMIT,'shard bound')
        result.append(dict(layout=layout,layout_sha256=digest(canonical(layout))))
    require(2<=len(result)<=16,'number of numeric parts')
    return result


def specification(size,mode,parent=None):
    d,n,count,manifest,body = SIZES[size]
    parts = layouts(size,mode)
    fields = sum(v['layout']['elements'] for v in parts)
    spec = dict(schema=SCHEMA,size=size,kind=mode,decoder_sha256=source_sha(),
                numerical_parts=parts,layout_sha256=digest(canonical(parts)),stored_scalars=fields,
                parent_manifest_sha256=manifest,phrase_manifest_sha256=body)
    if mode=='stem':
        spec.update(operator='paired-renewal.binary32.first-drive.1',width=d,layers=n,
                    output_dtype='F32LE',expanded_scalars=count,
                    output_layout_sha256=digest(canonical(original_layout(size))),
                    expanded_tensors=len(original_layout(size)),active_replacement=EDIT,
                    immutable_without_delta=fields-4*d,edit_coordinates=4*d,
                    rounding='F64 basis, F32 core and scale, F64 driving term, F32 sum then F32 signed edit')
    else:
        require(type(parent) is str and len(parent)==64,'stem graph pin')
        spec.update(operator='clipped-binary32-readout.1',parent_stem_sha256=parent,
                    event_dataset_sha256=EVENT_INPUT[size],source='reserve',index=0,edit_coordinates=3)
    return spec


def column_digest(named):
    h = sha256()
    for k in sorted(named):
        h.update(k.encode('ascii')+b'='+named[k].encode('ascii')+b'\n')
    return h.hexdigest()


def payload(blob,layout,identity):
    require(len(blob)==layout['bytes'] and digest(blob)==identity,'part length or digest')
    dtype = np.dtype(TYPES[layout['encoding']])
    values = np.frombuffer(blob,dtype=dtype)
    require(np.isfinite(values).all(),'non-finite part')
    result = {}
    cursor = 0
    for t in layout['variables']:
        require(t['element_offset']==cursor and t['byte_offset']==cursor*dtype.itemsize,'part offset')
        n = math.prod(t['shape'])
        require(n>0 and t['name'] not in result and t['byte_length']==dtype.itemsize*n,'part field')
        result[t['name']] = values[cursor:cursor+n].reshape(t['shape'])
        cursor += n
    require(cursor==len(values)==layout['elements'],'part coverage')
    return result


def exact_bytes(path,pin,limit):
    require(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=limit,'file shape')
    with path.open('rb') as f:
        raw = f.read(limit+1)
    require(0<len(raw)<=limit and digest(raw)==pin,'file identity')
    return raw


def verify_descriptor(desc,size,mode,parent):
    spec = specification(size,mode,parent)
    require(canonical(desc['spec'])==canonical(spec),'named layout or operator mismatch')
    require(desc['spec_sha256']==digest(canonical(spec)),'layout checksum')
    parts = spec['numerical_parts']
    require(len(desc['content'])==len(parts),'part count')
    for row,slot in zip(desc['content'],parts,strict=True):
        require(canonical(row['index'])==canonical(slot['layout']['index']) and
                row['layout_sha256']==slot['layout_sha256'],'part index')
    return parts


def load_parts(root,size,mode,pin,parent=None):
    desc = parse(exact_bytes(root/(mode+'.json'),pin,1<<20))
    parts = verify_descriptor(desc,size,mode,parent)
    arrays = {}
    for row,group in zip(desc['content'],parts,strict=True):
        spec = group['layout']
        path = root/spec['file']
        data = exact_bytes(path,row['payload_sha256'],spec['bytes'])
        require(len(data)==spec['bytes'],'truncated part')
        fields = payload(data,spec,row['payload_sha256'])
        require(not (fields.keys()&arrays.keys()),'duplicate name')
        arrays.update(fields)
    return desc,arrays


def tensor_rows(name,shape,assets,n,d):
    if name in assets:
        yield assets[name]
        return
    _,number,site,kind = name.split('.')
    if kind=='bias':
        yield (assets['clock']-4).astype('<f4') if site=='time' else np.zeros(d,dtype='<f4')
        return
    j = int(number)
    c = assets['basis']
    cols = np.arange(d)
    sign = 1-2*(cols%2)
    alpha = (math.sqrt(d)/8)/(math.sqrt(n)*(d//16)*.7285917876150405)
    for i in range(0,d,64):
        rows = cols[i:i+64]
        lane = (rows//2)%4
        if site=='drive':
            m = c[np.ix_((rows+17*j+1)%d,(cols+31*j+3)%d)]
            base = (.25*m).astype('<f4')
            extra = .4*sign[rows,None]*c[:,lane].T*4/math.sqrt(d)
            out = np.float32(.08)*base+extra
        elif site=='time':
            m = c[np.ix_((rows+29*j+5)%d,(d-1-cols+11*j)%d)]
            base = (.125*m).astype('<f4')
            out = np.float32(.16)*base+4*c[:,lane+4].T*4/math.sqrt(d)
        elif site=='gate':
            m = c[np.ix_((rows+37*j+7)%d,(cols+23*j+9)%d)]
            out = np.float32(.2)*(.125*m).astype('<f4')
        elif site=='out':
            base = (.001*c[:,rows].T).astype('<f4')
            out = base+alpha*c[np.ix_(rows,32+cols//2%8)]*sign
        else:
            raise ValueError('unknown matrix')
        yield np.ascontiguousarray(out,dtype='<f4')


def materialize(size,assets,sources,stage=None):
    d,n,numel,manifest_sha,edit_sha = SIZES[size]
    old = json.loads(exact_bytes(sources/'parent.json',manifest_sha,1<<20))
    edits = json.loads(exact_bytes(sources/'drive.json',edit_sha,1<<20))
    first = edits['edited'][0]
    require(first['block']==EDIT and edits['parent']==manifest_sha and
            digest(assets['first.rows'])==edits['factors_sha256'],'wrong edit identity')
    original,active,changed,count = {},{},0,0
    tensors = []
    for (name,shape),t in zip(original_layout(size),old['tensors'],strict=True):
        require((t['name'],t['shape'],t['dtype'])==(name,shape,'<f4'),'wrong output layout')
        a,b = sha256(),sha256()
        values = 0
        file = name+'.f32le'
        sink = (stage/file).open('xb') if stage else None
        try:
            for rows in tensor_rows(name,shape,assets,n,d):
                require(rows.dtype=='<f4' and np.isfinite(rows).all(),'output type')
                a.update(rows)
                if name==EDIT:
                    old_piece = rows
                    rows = rows.copy()
                    for k in range(8):
                        term = assets['first.rows'][k//2]
                        rows[k::8] += term if k%2==0 else -term
                    changed += int((old_piece!=rows).sum())
                b.update(rows)
                if sink:
                    sink.write(rows.tobytes())
                values += rows.size
        finally:
            if sink:
                sink.close()
        original[name],active[name] = a.hexdigest(),b.hexdigest()
        require(original[name]==t['payload_sha256'] and values==math.prod(shape),'parent mismatch '+name)
        expected = first['post'] if name==EDIT else original[name]
        require(active[name]==expected,'active mismatch '+name)
        if stage:
            exact_bytes(stage/file,active[name],values*4)
        tensors.append(dict(name=name,file=file,shape=shape,dtype='F32LE',payload_sha256=active[name]))
        count += values
    require(changed==first['changed'] and first['pre']==original[EDIT] and count==numel,'coverage')
    facts = dict(verified_original_tensors=len(original),verified_active_tensors=len(active),
                 parameters=count,bytes=4*count,first_changed=changed,base=column_digest(original),
                 active=column_digest(active),first=active[EDIT])
    if stage:
        (stage/'layout.json').write_bytes(canonical(dict(facts=facts,tensors=tensors)))
    return facts


def event_output(desc,arrays):
    row = np.concatenate([arrays[k] for k in ('MEM.scale','LEARN.scale','PRED.intercept')])
    check = desc['probe']
    x = np.frombuffer(bytes.fromhex(check['features_f32le']),dtype='<f4')
    require(x.shape==(3,) and x[2]==1 and np.isfinite(x).all(),'event input')
    p = np.float32(np.clip(np.sum(row*x,dtype='<f4'),0.,1.))
    require(p.tobytes().hex()==check['issued_f32le'],'event output')
    return dict(input_bytes=12,mutable_parameters=3,stored_bytes=row.nbytes,prediction=float(p))


def verify(root,index,size,out=None):
    require(index['schema']==SCHEMA and index['decoder_sha256']==source_sha(),'decoder pin')
    entry = index['profiles'][size]
    folder = root/size
    require(not folder.is_symlink(),'profile directory')
    spec,a = load_parts(folder,size,'stem',entry['stem_sha256'])
    tiny,b = load_parts(folder,size,'event',entry['event_sha256'],entry['stem_sha256'])
    files = {p['layout']['file'] for p in spec['spec']['numerical_parts']+tiny['spec']['numerical_parts']}
    require({p.name for p in folder.iterdir()}==files|{'stem.json','event.json','drive.json','parent.json'},
            'unexpected assets')
    event = event_output(tiny,b)
    if out:
        out.mkdir(parents=True,exist_ok=True)
        require(not (out/size).exists(),'destination exists')
        with tempfile.TemporaryDirectory(dir=out) as temp:
            stage = Path(temp)/size
            stage.mkdir()
            facts = materialize(size,a,folder,stage)
            require(facts==entry['expected'],'target comparison')
            stage.rename(out/size)
    else:
        facts = materialize(size,a,folder)
        require(facts==entry['expected'],'target comparison')
    return dict(size=size,stem=entry['stem_sha256'],event=entry['event_sha256'],
                stored=spec['spec']['stored_scalars'],readout=event,**facts)


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('external_index',type=Path)
    cli.add_argument('sizes',nargs='+',choices=tuple(SIZES))
    cli.add_argument('--out',type=Path,help='optional destination for expanded row-major F32LE files')
    args = cli.parse_args()
    index = parse(args.external_index.read_bytes())
    for profile in args.sizes:
        print(json.dumps(verify(args.root,index,profile,args.out),sort_keys=True,allow_nan=False),flush=True)
