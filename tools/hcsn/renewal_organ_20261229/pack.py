"""Lossless checkpoint packing. Input is the written FP32 files, not a formula seed.

Rows and columns of two measured bases are permuted to reconstruct the dense
blocks. A phase table plus exact exception values encodes each measured basis.
All other arrays, including the learned-by-construction ink head, are stored.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import numpy as np


def digest(a):
    buffer = io.BytesIO()
    np.save(buffer,a,allow_pickle=False)
    return hashlib.sha256(buffer.getbuffer()).hexdigest()


def table_index(d):
    t = ((2*np.arange(d)[:,None]+1)*np.arange(d)) % (4*d)
    t = np.minimum(t, 4*d-t)
    t[:,0] = 2*d+1
    return t


def indices(d,layer,site):
    a = np.arange(d)
    if site == 'drive':
        return (a+17*layer+1)%d, (a+31*layer+3)%d
    if site == 'time':
        return (a+29*layer+5)%d, (d-1-a+11*layer)%d
    if site == 'gate':
        return (a+37*layer+7)%d, (a+23*layer+9)%d
    raise ValueError('unknown projection')


def encode(folder, output):
    m = (folder/'manifest.json').read_bytes()
    meta = json.loads(m)
    d = meta['tensors']['input_projection.bias']['count']
    def read(name):
        x = np.load(folder/(name+'.npy'),allow_pickle=False)
        if digest(x) != meta['tensors'][name]['sha256']:
            raise ValueError('source mismatch '+name)
        return x
    z = dict(manifest=np.frombuffer(m,'u1'))
    for name,spec in meta['tensors'].items():
        if not (name.startswith('blocks.') and name.endswith('.weight')):
            z[name] = read(name)
    row,col = indices(d,0,'drive')
    b = np.empty((d,d),dtype='<f4')
    b[np.ix_(row,col)] = read('blocks.0.drive.weight')
    t = table_index(d)
    for key,x in (('basis',b),('output',read('blocks.0.out.weight').T.copy())):
        table = np.zeros(2*d+2,dtype='<f4')
        table[t] = x
        idx = np.flatnonzero(table[t].view('u4') != x.view('u4'))
        z[key] = table
        z[key+'_idx'] = idx.astype('<i4')
        z[key+'_patch'] = x.ravel()[idx]
    with output.open('xb') as f:
        np.savez_compressed(f,**z)


def restore(archive, destination=None, expected_manifest=None):
    with np.load(archive, allow_pickle=False) as z:
        raw = z['manifest'].tobytes()
        identity = hashlib.sha256(raw).hexdigest()
        if expected_manifest and identity != expected_manifest:
            raise ValueError('wrong manifest')
        meta = json.loads(raw)
        d = meta['tensors']['input_projection.bias']['count']
        if d not in (64,1024,2048,2560):
            raise ValueError('unsupported width')
        if destination:
            destination.mkdir(parents=True,exist_ok=False)
        t = table_index(d)
        def base(k):
            a = z[k][t]
            a.ravel()[z[k+'_idx']] = z[k+'_patch']
            return a
        b, out = base('basis'), base('output').T.copy()
        checked = 0
        for name,spec in meta['tensors'].items():
            if any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789_.' for c in name):
                raise ValueError('invalid tensor name')
            if name.startswith('blocks.') and name.endswith('.weight'):
                _,layer,site,_ = name.split('.')
                if site == 'out':
                    a = out
                else:
                    a = b[np.ix_(*indices(d,int(layer),site))]
                    if site != 'drive':
                        a *= .5
            else:
                a = z[name]
            if a.dtype != '<f4' or list(a.shape)!=spec['shape'] or digest(a)!=spec['sha256']:
                raise ValueError('reconstruction mismatch '+name)
            checked += a.size
            if destination:
                np.save(destination/(name+'.npy'),a,allow_pickle=False)
        if checked != meta['total']['count']:
            raise ValueError('incomplete checkpoint')
        if destination:
            (destination/'manifest.json').write_bytes(raw)
    return dict(manifest_sha256=identity, scalars=checked, tensors=len(meta['tensors']),
                packed_bytes=archive.stat().st_size,
                packed_sha256=hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('archive',type=Path)
    p.add_argument('--encode',type=Path)
    p.add_argument('--restore',type=Path)
    p.add_argument('--manifest-sha256')
    a = p.parse_args()
    if a.encode:
        encode(a.encode,a.archive)
    print(json.dumps(restore(a.archive,a.restore,a.manifest_sha256),indent=2),flush=True)
