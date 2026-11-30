"""Read-only descriptive statistics of two complete, layout-qualified original PTs.

The compiled, authenticated tensor layout is data. Pickle is never executed.
Statistics diagnose geometry; no task quality or causal effect is inferred.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time
import zipfile
import numpy as np


LAYOUT_SHA='82d17713acc23906d14a7e65d650973bdbfb1fd9d9d2575c1c0f4c3f32e60c04'
BUFFER_NAMES={'proj','center','pos'}|{f'cells.{i}.{n}' for i in (0,1) for n in ('at','edges','equity','loss','reset')}
GEOMETRY=['proj','center','head.0.weight','head.1.weight','head.2.weight']


def sha(raw):return hashlib.sha256(raw).hexdigest()


def stats(value):
    x=np.asarray(value,dtype=np.float64)
    if not np.isfinite(x).all():raise ValueError('nonfinite original tensor')
    return dict(words=x.size,minimum=float(x.min()),maximum=float(x.max()),mean=float(x.mean()),
        standard_deviation=float(x.std()),l2_norm=float(np.linalg.norm(x.reshape(-1))),
        exact_zero_words=int(np.count_nonzero(x==0)))


def main(layout_path,full_path,noprice_path,output):
    started,cpu=time.monotonic(),time.process_time();out=Path(output);out.mkdir(mode=0o700)
    raw=Path(layout_path).read_bytes();assert len(raw)==43334 and sha(raw)==LAYOUT_SHA
    layout=json.loads(raw);values={};report=dict(schema='hepta.scalenet.original-full-weight-descriptive-audit.v1',
        status='FAILED',checkpoint_families={},between_trained_parents={},pickle_executed=False,torch_imported=False,
        model_forwards=0,gradients=0,optimizer_calls=0,weight_writes=0,task_quality_measured=False,
        causal_ablation=False,production_adoption=False,source_layout_sha256=LAYOUT_SHA,
        interpretation='Two differently trained parents, not a same-parent price-channel intervention; no quality inference from norms or rank.')
    private={};svds=0
    for name,path in [('full',full_path),('noprice',noprice_path)]:
        profile=next(p for p in layout['profiles'] if p['name']==name)
        raw=Path(path).read_bytes();assert len(raw)==profile['checkpoint_bytes'] and sha(raw)==profile['checkpoint_sha256']
        tensors={}
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            entries=profile['layout']['members']; assert len(z.namelist())==len(set(z.namelist()))==len(entries)==36
            assert set(z.namelist())=={x['name'] for x in entries} and z.testzip() is None
            for entry in entries:
                data=z.read(entry['name']);assert len(data)==entry['bytes'] and sha(data)==entry['sha256'] and z.getinfo(entry['name']).CRC==entry['crc32']
            storages=[]
            for item in profile['layout']['tensors']:
                assert item['dtype']=='F32' and item['storage_offset_words']==0
                shape=tuple(item['shape']);expected=[];step=1
                for dim in reversed(shape):expected.append(step);step*=dim
                assert list(reversed(expected))==item['stride'] and step==item['storage_words']
                storage=item['storage_key'];storages.append(storage)
                data=z.read(profile['layout']['archive_prefix']+'/data/'+storage)
                assert len(data)==step*4
                tensors[item['name']]=np.frombuffer(data,dtype='<f4').reshape(shape).copy()
            assert len(storages)==len(set(storages))==30
        values[name]=tensors
        row=dict(checkpoint=dict(bytes=len(raw),sha256=sha(raw)),tensor_count=len(tensors),
            total_words=sum(a.size for a in tensors.values()),
            trainable_tensor_count=sum(n not in BUFFER_NAMES for n in tensors),
            trainable_words=sum(a.size for n,a in tensors.items() if n not in BUFFER_NAMES),
            buffer_tensor_count=sum(n in BUFFER_NAMES for n in tensors),
            buffer_words=sum(a.size for n,a in tensors.items() if n in BUFFER_NAMES),
            tensors={},geometry={},signal_physical_blocks={})
        for tensor,value in tensors.items():row['tensors'][tensor]=dict(shape=list(value.shape),f32_word_sha256=sha(value.tobytes()),kind='buffer' if tensor in BUFFER_NAMES else 'parameter',**stats(value))
        for tensor in GEOMETRY:
            x=tensors[tensor].astype(np.float64);singular=np.linalg.svd(x,compute_uv=False);svds+=1
            threshold=max(x.shape)*np.finfo(np.float64).eps*singular[0]
            row['geometry'][tensor]=dict(singular_values=int(len(singular)),
                numeric_rank=int(np.count_nonzero(singular>threshold)),rank_threshold=float(threshold),
                largest_singular_value=float(singular[0]),smallest_singular_value=float(singular[-1]),
                condition_number=float(singular[0]/singular[-1]) if singular[-1]>0 else None,
                stable_rank=float(np.sum(singular**2)/singular[0]**2) if singular[0]>0 else 0.0,
                row_norm_minimum=float(np.linalg.norm(x,axis=1).min()),row_norm_maximum=float(np.linalg.norm(x,axis=1).max()))
            private[name+'_'+tensor.replace('.','_')+'_singular_values']=singular
        for layer in (0,1):
            for connection in ('inp','fb'):
                key=f'cells.{layer}.{connection}.weight';x=tensors[key]
                assert x.shape==(692,346)
                row['signal_physical_blocks'][key]=dict(signal_rows=stats(x[:346]),physical_rows=stats(x[346:]))
        report['checkpoint_families'][name]=row
    assert set(values['full'])==set(values['noprice'])
    for name,x in values['full'].items():
        y=values['noprice'][name];assert x.shape==y.shape
        delta=y.astype(np.float64)-x.astype(np.float64)
        report['between_trained_parents'][name]=dict(total_words=x.size,
            differing_f32_words=int(np.count_nonzero(x.view('<u4')!=y.view('<u4'))),
            l2_difference=float(np.linalg.norm(delta.reshape(-1))),
            maximum_absolute_difference=float(np.max(np.abs(delta))))
    assert all(x['total_words']==1047612 and x['trainable_words']==1000244 and x['buffer_words']==47368 for x in report['checkpoint_families'].values())
    for name,path in [('full',full_path),('noprice',noprice_path)]:assert sha(Path(path).read_bytes())==report['checkpoint_families'][name]['checkpoint']['sha256']
    with (out/'PRIVATE_SPECTRA.npz').open('xb') as f:np.savez_compressed(f,**private)
    report.update(status='COMPLETE',original_inputs_unchanged=True,svd_calls=svds,
        numpy=np.__version__,body_cpu_seconds=time.process_time()-cpu,body_wall_seconds=time.monotonic()-started,
        body_cost_excludes_imports_and_final_summary_write=True)
    with (out/'RESULT.json').open('x') as f:json.dump(report,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps(dict(status=report['status'],svd_calls=svds,
        checkpoint_geometry={n:r['geometry'] for n,r in report['checkpoint_families'].items()},
        unchanged_tensor_names=[n for n,x in report['between_trained_parents'].items() if x['differing_f32_words']==0],
        body_cpu_seconds=report['body_cpu_seconds'],body_wall_seconds=report['body_wall_seconds']),sort_keys=True))


if __name__=='__main__':main(*sys.argv[1:])
