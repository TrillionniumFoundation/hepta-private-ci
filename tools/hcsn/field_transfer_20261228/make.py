"""Build two distinct numerical graphs. No execution, host identity or handoff is fabricated."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import shutil

import numpy as np

if __package__:
    from . import graph as g
else:
    import graph as g

PACKS = {'0.1B':'cd2cd9f884d90288aab93f94578e745d0c9ba17916ec1e1a6dc4661633891ab8',
         '0.5B':'d31ae3ef503a703e5490e30778c94b05a02258a84548ad3d58e276b2ffefdd1e',
         '1B':'dd851a01aa5522eaff704c4d2433f76c38c8834a8250606a4a659c722e935db3'}


def write_parts(folder,spec,arrays,probe=None):
    named = set()
    items = []
    for slot in spec['numerical_parts']:
        layout = slot['layout']
        path = folder/layout['file']
        with path.open('xb') as f:
            for var in layout['variables']:
                name = var['name']
                a = arrays[name]
                g.require(name not in named and list(a.shape)==var['shape'] and
                          a.dtype==g.TYPES[layout['encoding']] and np.isfinite(a).all(),'array')
                g.require(f.tell()==var['byte_offset'],'offset')
                named.add(name)
                f.write(a.tobytes(order='C'))
            g.require(f.tell()==layout['bytes'],'output size')
        items.append(dict(index=layout['index'],layout_sha256=slot['layout_sha256'],
                          payload_sha256=g.digest(path.read_bytes())))
    g.require(named==set(arrays),'unbound fields')
    desc = dict(spec=spec,spec_sha256=g.digest(g.canonical(spec)),content=items)
    if probe is not None:
        desc['probe'] = probe
    raw = g.canonical(desc)
    (folder/(spec['kind']+'.json')).write_bytes(raw)
    return g.digest(raw),[dict(file=v['layout']['file'],bytes=v['layout']['bytes'],
                               encoding=v['layout']['encoding'],elements=v['layout']['elements'],**item)
                          for v,item in zip(spec['numerical_parts'],items,strict=True)]


def make(packed,edit,events,target,size):
    d,n,count,parent_pin,body_pin = g.SIZES[size]
    folder = target/size
    folder.mkdir()
    original = g.exact_bytes(packed/size/'manifest.json',parent_pin,1<<20)
    edited = g.exact_bytes(edit/size/'body.json',body_pin,1<<20)
    first = json.loads(edited)['edited'][0]
    (folder/'parent.json').write_bytes(original)
    (folder/'drive.json').write_bytes(edited)
    # Only the public fixed factors and non-block arrays become the transmitted field.
    data = g.exact_bytes(packed/size/'factors.npz',PACKS[size],g.LIMIT)
    with np.load(BytesIO(data),allow_pickle=False) as z:
        g.require(len(z.files)==len(set(z.files)),'duplicate source keys')
        arrays = {k:z[k] for k in z.files}
    arrays['first.rows'] = np.load(edit/size/'factors.npy',allow_pickle=False)
    g.require(g.digest(np.ascontiguousarray(arrays['first.rows']))==json.loads(edited)['factors_sha256'],
              'first drive source')
    expected = {r['name']:r['payload_sha256'] for r in json.loads(original)['tensors']}
    base = g.column_digest(expected)
    g.require(first['block']==g.EDIT and expected[g.EDIT]==first['pre'],'prior weight')
    expected[g.EDIT] = first['post']
    controls = dict(verified_original_tensors=len(expected),verified_active_tensors=len(expected),
                    parameters=count,bytes=4*count,first_changed=first['changed'],
                    base=base,active=g.column_digest(expected),first=first['post'])
    spec = g.specification(size,'stem')
    full,shards = write_parts(folder,spec,arrays)
    # The historical three-scalar readout belongs to a separate, dependent graph.
    record = g.exact_bytes(events/(size+'.npz'),g.EVENT_INPUT[size],g.LIMIT)
    with np.load(BytesIO(record),allow_pickle=False) as z:
        w = z['weights'][0]
        x = z['features'][0]
        p = z['events'][0,0]
    g.require(w.dtype==x.dtype=='<f4' and w.shape==x.shape==(3,) and float(np.float32(p))==p,'event')
    values = {'MEM.scale':w[:1],'LEARN.scale':w[1:2],'PRED.intercept':w[2:]}
    probe = dict(features_f32le=x.tobytes().hex(),issued_f32le=np.float32(p).tobytes().hex())
    tiny,coeffs = write_parts(folder,g.specification(size,'event',full),values,probe)
    return dict(stem_sha256=full,event_sha256=tiny,expected=controls,
                stem_parts=shards,event_parts=coeffs,
                stem_elements=spec['stored_scalars'],stem_bytes=sum(s['bytes'] for s in shards),
                dense_F32_min_parts=(count*4+g.LIMIT-1)//g.LIMIT)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for n in ('packed','edit','events','out','index'):
        parser.add_argument(n,type=Path)
    args = parser.parse_args()
    g.require(not args.index.exists(),'index exists')
    args.out.mkdir(parents=True)
    shutil.copyfile(Path(g.__file__),args.out/'graph.py')
    profiles = {s:make(args.packed,args.edit,args.events,args.out,s) for s in g.SIZES}
    raw = g.canonical(dict(schema=g.SCHEMA,decoder_sha256=g.source_sha(),profiles=profiles))
    with args.index.open('xb') as f:
        f.write(raw)
    print(g.digest(raw))
