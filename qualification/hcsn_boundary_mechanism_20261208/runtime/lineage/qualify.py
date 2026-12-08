"""Export the complete phase network and compare a fresh Rust process with PyTorch."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from time import perf_counter
import zlib
import numpy as np
import torch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE.parent/'gpu_pen'))
from build import build
from experiment import Net


def sha(v):
    return hashlib.sha256(v).hexdigest()


def spike_reference(net, x):
    from torch.nn import functional as f
    import math
    p=net.embed(x).sigmoid()*(len(net.table)-1)
    i=p.long().clamp(max=len(net.table)-2)
    e,l=net.table[i].lerp(net.table[i+1],(p-i).unsqueeze(-1)).unbind(-1)
    d=.15+1.7*torch.sigmoid(f.softplus(net.gain[1])*l-f.softplus(net.gain[0])*e)
    v=torch.zeros_like(d[:,0]);hits=torch.zeros(len(x),dtype=torch.int64)
    min_distance=float('inf')
    for drive in d.unbind(1):
        free=drive+(v-drive)*math.exp(-.2)
        min_distance=min(min_distance,float((free-.5).abs().min()))
        h=free>=.5
        ds=torch.where(h,drive,torch.ones_like(drive));vs=torch.where(h,v,torch.zeros_like(v))
        r=.2-torch.log((ds-vs)/(ds-.5))
        v=torch.where(h,-ds*torch.expm1(-r),free)
        hits+=h.sum(1)
    return hits,min_distance


def fixture(archive):
    with tempfile.TemporaryDirectory() as d:
        script=Path(d)/'payload.py';build(archive,script)
        payload=script.read_text().split('\nPAYLOAD=',1)[1].splitlines()[0].strip("'")
        body=zlib.decompress(base64.b64decode(payload))
        with np.load(io.BytesIO(body)) as data:
            return {k:data[k] for k in data},sha(body)


def cold(command,model,pin,data):
    return subprocess.run([str(command.resolve()),str(model.resolve()),pin],input=data,capture_output=True,check=False)


def packet(rows):
    return b'PEN8RAW1'+struct.pack('<I',len(rows))+rows.astype('u1').tobytes()


def negatives(command,model,pin,one):
    bits=model.read_bytes();frame=packet(one)
    bad_cases={}
    def reject(label,path,expected,inputs):
        result=cold(command,path,expected,inputs)
        assert result.returncode!=0 and result.stdout==b'',label
        bad_cases[label]=result.stderr.decode().strip()
    reject('wrong_expected_hash',model,'0'*64,frame)
    reject('nonhex_expected_hash',model,'!'*64,frame)
    reject('bad_input_magic',model,pin,b'wrong!!!'+frame[8:])
    for name,wire in [('truncated_header',frame[:3]),('no_rows',b'PEN8RAW1'+struct.pack('<I',0)),
                      ('oversize_rows',b'PEN8RAW1'+struct.pack('<I',100001)),('truncated_row',frame[:-1]),
                      ('trailing_input',frame+b'!'),('bad_second_row',b'PEN8RAW1'+struct.pack('<I',2)+frame[12:]+bytes([255])*16)]:
        reject(name,model,pin,wire)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'negative.bin'
        def bad(label,blob):
            path.write_bytes(blob);reject(label,path,sha(blob),frame)
        bad('extra_weight_bytes',bits+b'0')
        bad('truncated_weights',bits[:-1])
        bad('unknown_model_schema',b'BADSCH01'+bits[8:])
        def change(label,offset,value):
            buf=bytearray(bits);struct.pack_into('<f',buf,8+4*offset,value);bad(label,buf)
        change('nonfinite_weight',100,float('nan'));change('infinite_weight',2650,float('inf'))
        change('zero_scale',2,0);change('invalid_mean',0,101)
        change('invalid_price_endpoint',4,.5);change('nonmonotone_equity',4+204,.0)
        # A finite but extreme readout must fail on overflow, rather than emit NaN/Inf.
        extreme=bytearray(bits);head=4+2050+48+24+48
        for i in range(48):struct.pack_into('<f',extreme,8+4*(head+i),3.4e38)
        bad('overflowing_logits',extreme)
    return bad_cases


def qualify(a):
    torch.set_num_threads(1)
    source=json.loads(a.result.read_text())
    fs,fixture_sha=fixture(a.archive)
    assert source['fixture_sha']==fixture_sha and source['test']==3498 and source['train']==7494
    assert source['device_check']==10416
    row=next(r for r in source['rows'] if r['name']=='phase')
    xt=torch.from_numpy(fs['xt']).reshape(-1,8,2).float()
    train=torch.from_numpy(fs['x']).reshape(-1,8,2).float()
    mean=train.mean((0,1));sd=train.std((0,1),unbiased=False)
    state=row['state']
    fields={'embed.weight':(24,2),'embed.bias':(24,),'gain':(2,24),'head.weight':(10,48),'head.bias':(10,)}
    assert set(state)==set(fields)
    arrays=[mean.numpy(),sd.numpy(),fs['native']]
    assert arrays[-1].shape==(1025,2)
    for k,shape in fields.items():
        x=np.asarray(state[k],dtype='<f4');assert x.shape==shape
        arrays.append(x)
    assert all(np.isfinite(v).all() for v in arrays)
    model=b'HCSNPD01'+b''.join(v.astype('<f4').tobytes() for v in arrays)
    pin=sha(model)
    assert len(model)==10664
    a.model.write_bytes(model)
    net=Net('phase',torch.from_numpy(fs['native'])).eval()
    net.load_state_dict({**{'table':net.table},**{k:torch.tensor(v,dtype=torch.float32) for k,v in state.items()}},strict=True)
    norm=(xt-mean)/sd
    with torch.inference_mode():
        expect=torch.cat([net(v) for v in norm.split(512)]).numpy()
        hits=[];min_gap=1.
        for v in norm.split(512):
            c,margin=spike_reference(net,v);hits.extend(c.tolist());min_gap=min(min_gap,margin)
    binary=packet(fs['xt'])
    now=perf_counter();out=cold(a.reader,a.model,pin,binary);elapsed=perf_counter()-now
    assert out.returncode==0,out.stderr
    wire=out.stdout
    assert wire[:8]==b'PENLOG01' and struct.unpack_from('<I',wire,8)==(3498,)
    typ=np.dtype([('class','u1'),('spikes','<u2'),('logits','<f4',(10,))])
    arr=np.frombuffer(wire[12:],dtype=typ)
    assert len(arr)==3498
    l=arr['logits'];pred=arr['class'];ref=expect.argmax(1)
    assert np.array_equal(l.argmax(1),pred)
    err=np.abs(l-expect); idx=np.unravel_index(np.argmax(err),err.shape)
    ref25=np.asarray(row['replay25'],dtype=np.float32)
    gpu_diff=np.abs(l[:25]-ref25)
    labels=fs['yt']
    replay=cold(a.reader,a.model,pin,binary)
    assert out.stdout==replay.stdout and replay.returncode==0
    report=dict(device=source['device'],reported_device_name=source['model'],source_torch=source['torch'],
        reference_torch=torch.__version__,source_result_sha256=sha(a.result.read_bytes()),model_sha256=pin,
        fixture_npz_sha256=fixture_sha,archive_sha256=sha(a.archive.read_bytes()),
        bytes=len(model),rows=len(arr),logits=arr['logits'].size,wire_order=['class','total_spikes','ten_logits'],
        normalization_mean=mean.tolist(),normalization_population_sd=sd.tolist(),
        table_sha256=sha(fs['native'].astype('<f4').tobytes()),wire_input_sha256=sha(binary),
        wire_output_sha256=sha(wire),rust_class_sha256=sha(pred.tobytes()),cpu_torch_class_sha256=sha(ref.astype('u1').tobytes()),
        cuda_or_cpu_source_correct=row['full'][0],rust_correct=int((pred==labels).sum()),
        ref_correct=int((ref==labels).sum()),classification_disagreements=int((pred!=ref).sum()),
        spike_count_disagreements=int((arr['spikes']!=hits).sum()),total_spikes=int(arr['spikes'].sum()),
        min_ref_hit_threshold_distance=min_gap,smallest_ref_class_margin=float(np.diff(np.sort(expect,axis=1)[:,-2:]).min()),
        max_logit_abs=float(err.max()),mean_logit_abs=float(err.mean()),p99_logit_abs=float(np.quantile(err,.99)),
        within_0003_count=int((err<=.003).sum()),worst_row_and_class=list(map(int,idx)),worst_native=float(l[idx]),
        worst_cpu_torch=float(expect[idx]),source_trace_250_max=float(gpu_diff.max()),
        source_trace_250_mean=float(gpu_diff.mean()),
        source_trace_cpu_ref_250_max=float(np.max(abs(expect[:25]-ref25))),
        source_trace_25_argmax_agree=int((l[:25].argmax(1)==ref25.argmax(1)).sum()),
        class_disagreements=[{'index':int(k),'native':int(pred[k]),'cpu_reference':int(ref[k]),
                              'true':int(labels[k]),'native_logits':l[k].tolist(),'cpu_logits':expect[k].tolist()}
                             for k in np.flatnonzero(pred!=ref)],
        cpu_reference_gate=bool(np.array_equal(pred,ref) and np.array_equal(arr['spikes'],hits)
                                and np.max(err)<=.003),
        native_process_wall_s=elapsed,byte_identical_second_cold_process=True,
        rejection_checks=negatives(a.reader,a.model,pin,fs['xt'][:1]))
    if a.predictions is not None:
        a.predictions.write_bytes(zlib.compress(wire,9))
    a.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:report[k] for k in ['device','model_sha256','rust_correct','ref_correct',
        'classification_disagreements','spike_count_disagreements','max_logit_abs','within_0003_count',
        'source_trace_250_max','native_process_wall_s']}))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('result','archive','reader','model','out'):
        p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--predictions',type=Path)
    qualify(p.parse_args())
