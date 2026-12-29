"""Archive complete arithmetic references as differences against fixed HIA trajectories."""
import argparse
from base64 import b64encode,b64decode
import json
from pathlib import Path
import zlib

import numpy as np
from verify import verify,HERE,rows
from stage import require,digest,read,D,Q,PARENT,ORIGINALS

MODES=('host','reduced')
PAIRS=16*D


def bind(meta,mode):
    require(meta['model']==PARENT and meta['source']==digest(HERE/'mirror.c') and
            meta['rust']==ORIGINALS['rust_consume_20261228/model.rs'] and
            ('-DSYSTEM_EXPM1' in meta['flags'])==(mode=='host'),'C model identity')


def hidden(stream):
    return np.array([r['h'] for r in stream],dtype='<i8')


def pack(args):
    _,_,streams,reports,_=verify(args.repo,args.directory)
    compact={}
    for mode in MODES:
        path=getattr(args,mode)
        data=path.with_suffix('.jsonl')
        meta=read(path)
        bind(meta,mode)
        require(digest(data)==meta['output'],'output digest')
        by_input={}
        for stream,r,c in zip(streams,reports,rows(data),strict=True):
            h=np.array(c['h'],dtype='<i8')
            require(c['repo']==r['repo'] and digest(h)==c['sha256'] and
                    h.shape==(16,D) and abs(h).max()<=8*Q,'mirror frame')
            delta=h-hidden(stream)
            require(np.max(abs(delta))<1<<31,'delta')
            rec=dict(sha256=digest(h),delta_i32le=b64encode(zlib.compress(
                delta.astype('<i4').tobytes(),level=9)).decode('ascii'))
            require(by_input.setdefault(r['inputs'],rec)==rec,'determinism')
        compact[mode]=dict(meta=meta,by_input=by_input)
    print(json.dumps(dict(references=compact,script=digest(HERE/'mirror.py')),
                     indent=2,allow_nan=False))


def unpack(directory,streams,reports):
    saved=read(directory/'MIRROR.json')
    require(saved['script']==digest(HERE/'mirror.py'),'script')
    references={}
    for mode in MODES:
        ref=saved['references'][mode]
        bind(ref['meta'],mode)
        require(set(ref['by_input'])=={r['inputs'] for r in reports},'coverage')
        buffers=[]
        output=[]
        for stream,r in zip(streams,reports,strict=True):
            entry=ref['by_input'][r['inputs']]
            z=zlib.decompressobj()
            data=z.decompress(b64decode(entry['delta_i32le'],validate=True),4*PAIRS+1)
            require(z.eof and not z.unused_data and len(data)==4*PAIRS,'compressed size')
            h=hidden(stream)+np.frombuffer(data,dtype='<i4').reshape(16,D)
            require(digest(h)==entry['sha256'] and abs(h).max()<=8*Q,'reference integrity')
            buffers.append(h)
            output.append(json.dumps(dict(repo=r['repo'],h=h.tolist(),sha256=digest(h)),
                                     separators=(',',':'))+'\n')
        require(digest(np.frombuffer(''.join(output).encode('ascii'),dtype='u1'))==
                ref['meta']['output'],'original mirror record')
        references[mode]=buffers
    return references


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('repo','directory',*MODES):
        p.add_argument(key,type=Path)
    pack(p.parse_args())
