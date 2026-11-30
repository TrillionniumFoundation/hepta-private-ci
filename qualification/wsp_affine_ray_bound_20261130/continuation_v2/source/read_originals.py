"""Authenticated old inputs only; no graph, target, model or policy construction."""
from fractions import Fraction
import copy
import gzip
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile
import numpy as np


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path, pin):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_size!=pin['bytes']:
        raise ValueError('original file size/type')
    b=p.read_bytes()
    if sha(b)!=pin['sha256']:raise ValueError('original complete byte identity')
    return b


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def fraction(x):
    return Fraction(int(x['numerator']),int(x['denominator']))


def decode_model(raw):
    plain=gzip.decompress(raw)
    if len(plain)>16<<20:raise ValueError('bounded original JSON')
    return json.loads(plain)


def model_head(model):
    return np.column_stack((np.asarray(model['network']['w2'],dtype='<f8'),
                            np.asarray(model['network']['b2'],dtype='<f8')))


def frames(raw, selected_stages, work):
    if raw[:8]!=b'HBFQ1\r\n\x00':raise ValueError('original frame magic')
    offset=8
    while offset<len(raw):
        header=raw[offset:offset+40]
        if len(header)!=40:raise ValueError('complete frame header')
        n=struct.unpack('>Q',header[:8])[0]
        if n>8<<20:raise ValueError('bounded frame payload')
        payload=raw[offset+40:offset+40+n]
        if len(payload)!=n or sha(payload)!=header[8:].hex():raise ValueError('original frame payload SHA')
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            names=z.namelist()
            if len(names)!=len(set(names)) or sum(i.file_size for i in z.infolist())>16<<20 or z.testzip() is not None:
                raise ValueError('original frame complete CRC/membership')
        with np.load(io.BytesIO(payload),allow_pickle=False) as z:
            record=json.loads(z['_record'].tobytes())
            if record['fit']!=53:raise ValueError('fixed original parent')
            work['original_frame_headers_authenticated']+=1
            if record['stage'] in selected_stages:
                arrays={name:z[name] for name in z.files if name!='_record'}
                observed={name:dict(shape=list(a.shape),dtype=a.dtype.str,bytes=a.nbytes,
                                   sha256=sha(a.tobytes(order='C'))) for name,a in arrays.items()}
                if observed!=record['arrays'] or any(a.dtype.hasobject for a in arrays.values()):
                    raise ValueError('original selected array words')
                work['original_selected_frame_arrays_read']+=len(arrays)
                yield record,arrays
        offset+=40+n
    if offset!=len(raw):raise ValueError('original complete frame tail')


def validate_cover(items):
    end=0x3ff0000000000000
    if len(items)!=20:raise ValueError('twenty original pending intervals')
    for ray in range(4):
        rows=sorted((x for x in items if x['ray']==ray),key=lambda x:x['lo'])
        cursor=0
        for x in rows:
            if type(x['lo']) is not int or type(x['hi']) is not int or x['lo']!=cursor or not x['lo']<=x['hi']<=end:
                raise ValueError('complete nonoverlapping inclusive word cover')
            if x['upper'] is None:raise ValueError('old bound available')
            fraction(x['upper']);cursor=x['hi']+1
        if cursor!=end+1:raise ValueError('complete original ray coverage')


def load(inputs, protocol, work):
    if set(inputs)!=set(protocol['original_inputs']):raise ValueError('fixed complete input roles')
    body={k:checked(v,protocol['original_inputs'][k]) for k,v in inputs.items()}
    historical=json.loads(body['historical_protocol']);spec=historical['fits']['53']
    if len(spec['graphs'])!=32 or len({x['world_index'] for x in spec['graphs']})!=32:
        raise ValueError('32 original GEN worlds')
    base=decode_model(body['model']);parent=model_head(base)
    if parent.shape!=(4,49) or not np.isfinite(parent).all():raise ValueError('original head')
    with np.load(io.BytesIO(body['hidden']),allow_pickle=False) as z:
        if z.files!=['H']:raise ValueError('original hidden array key')
        hidden=z['H']
    if hidden.shape!=(29215,49) or hidden.dtype!=np.dtype('<f8') or not hidden.flags.c_contiguous:
        raise ValueError('original complete H53 layout')
    if not np.isfinite(hidden).all() or np.any(np.abs(hidden)>1) or not np.all(hidden[:,48]==1):
        raise ValueError('original bounded H')
    keep={};heads={}
    for rec,arrays in frames(body['calibration_frames'],{'KEEP_SCORES','SAVED_CANDIDATE'},work):
        m=rec['metadata']
        if rec['stage']=='KEEP_SCORES':
            index=m['world_index']
            if index in keep:raise ValueError('duplicate original world score')
            keep[index]=arrays['scores']
        else:
            arm=m['arm'];candidate=decode_model(arrays['model_gzip'].tobytes());head=model_head(candidate)
            if (arm in heads or head.tobytes()!=arrays['head'].tobytes()
                    or sha(head.tobytes())!=m['head_sha256']
                    or sha(arrays['model_gzip'].tobytes())!=m['model_sha256']
                    or head[3].tobytes()!=parent[3].tobytes()):
                raise ValueError('complete serialized old endpoint identity')
            candidate['network']['w2']=base['network']['w2'];candidate['network']['b2']=base['network']['b2']
            if canonical(candidate)!=canonical(base):raise ValueError('protected old model fields')
            radius=sum((Fraction(float(x))**2 for x in parent[:3].flat),Fraction())/4
            delta=sum(((Fraction(float(x))-Fraction(float(y)))**2 for x,y in zip(head[:3].flat,parent[:3].flat)),Fraction())
            if delta>radius:raise ValueError('old exact Q147 ball')
            heads[arm]=head
    if set(heads)!=set(protocol['endpoint_order'])|{'KEEP'} or len(keep)!=32 or heads['KEEP'].tobytes()!=parent.tobytes():
        raise ValueError('five original calibration candidates and32 score contexts')
    frontiers=[];points=[]
    for rec,arrays in frames(body['ray_frames'],{'FRONTIER','POINT_COMPLETE'},work):
        if arrays:raise ValueError('original metadata-only ray records')
        if rec['stage']=='FRONTIER':frontiers.append(rec['metadata']['state'])
        else:points.append(rec['metadata'])
    if len(frontiers)!=18 or len(points)!=17:raise ValueError('complete old four-ray ledger')
    old=frontiers[-1];validate_cover(old['pending'])
    if old['removed'] or old['point_attempts']!=16 or old['best']['head_sha256']!=protocol['old_witness_head_sha256']:
        raise ValueError('exact old retained frontier identity')
    selected=[p for p in points if p['point_index']==old['best']['point_index']]
    if len(selected)!=1 or fraction(selected[0]['objective'])!=fraction(old['best']['objective']):
        raise ValueError('old authenticated witness objective')
    if any(selected[0].get(k) is not True for k in ('source_authenticated','serialized_model_verified','original_strict_scores_replayed','original_evaluate_replayed')):
        raise ValueError('old witness custody flags')
    worlds=[]
    for i,item in enumerate(spec['graphs']):
        key='graph_'+str(i).zfill(2);graph=decode_model(body[key]);index=item['world_index']
        if {k:protocol['original_inputs'][key][k] for k in ('bytes','sha256')}!={k:item['graph'][k] for k in ('bytes','sha256')}:
            raise ValueError('original graph protocol pin')
        if graph['state_order_sha256']!=item['state_order_sha256']:
            raise ValueError('original graph state ordering')
        lo,hi=item['row_start'],item['row_end'];h=hidden[lo:hi].copy();scores=keep[index]
        if hi-lo!=len(graph['states']) or h.shape!=(hi-lo,49) or scores.shape!=(hi-lo,6):
            raise ValueError('original H and score context')
        worlds.append(dict(graph=graph,h=h,scores=scores,world_index=index))
    if sum(len(w['h']) for w in worlds)!=14413:raise ValueError('all original fit53 GEN rows')
    return parent,[heads[a] for a in protocol['endpoint_order']],worlds,old,points
