"""Board energy and latency of four frozen, shape-identical image-tower interfaces on one allocated GPU."""
import ctypes as ct
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import threading
import time

import numpy as np
import torch

def gpu_counter():
    paths=set()
    for line in Path('/proc/self/maps').read_text().splitlines():
        p=line.split()[-1]
        if '/libcudart.so' in p:paths.add(p)
    if len(paths)!=1:raise RuntimeError("CUDA runtime identity unavailable")
    cudart=ct.CDLL(next(iter(paths)));bus=ct.create_string_buffer(64)
    if cudart.cudaDeviceGetPCIBusId(bus,len(bus),torch.cuda.current_device()):raise ValueError("CUDA PCI lookup failed")
    lib=ct.CDLL('libnvidia-ml.so.1');h=ct.c_void_p()
    if lib.nvmlInit_v2() or lib.nvmlDeviceGetHandleByPciBusId_v2(bus,ct.byref(h)):raise ValueError("NVML board lookup failed")
    def millijoules():
        qty=ct.c_ulonglong()
        try:return qty.value if lib.nvmlDeviceGetTotalEnergyConsumption(h,ct.byref(qty))==0 else None
        except AttributeError:return None
    def watts():
        qty=ct.c_uint()
        try:return qty.value/1000 if lib.nvmlDeviceGetPowerUsage(h,ct.byref(qty))==0 else None
        except AttributeError:return None
    return millijoules,watts,hashlib.sha256(bus.value).hexdigest()[:16]

def run_device(ph,block_s=1.5,blocks=7):
    torch.manual_seed(7750)
    assert torch.cuda.is_available()
    models={}
    for arm in ARMS:
        torch.manual_seed(38071)
        m=Dual(arm,ph).cuda().eval()
        models[arm]=m.image
    gen=torch.Generator(device='cuda').manual_seed(7750)
    xs={b:torch.rand((b,64,3),device='cuda',generator=gen) for b in (1,64)}
    info={'version':torch.__version__,'cuda':torch.version.cuda,'device':torch.cuda.get_device_name(),
          'timer':'synchronized batches of four eager forward passes; resident float32 tensors',
          'measurement':'GPU board only; input generation, allocation, disk, transfer, text tower and host costs excluded',
          'seeds':[38071,7750],'blocks':blocks,'minimum_seconds_per_block':block_s}
    with torch.inference_mode():
        for b in xs:
            for m in models.values():
                for _ in range(6):m(xs[b])
        torch.cuda.synchronize()
        info['preflight_gpu_matmul']=float((torch.arange(256,device='cuda',dtype=torch.float64).reshape(16,16)@torch.ones((16,16),device='cuda',dtype=torch.float64)).sum().item())
        try:energy,power,info['physical_pci_hash_prefix']=gpu_counter()
        except Exception as e:
            energy=lambda:None;power=lambda:None;info['counter_error']=str(e)
        rows=[]
        rng=np.random.default_rng(7750)
        for b in (1,64):
            for block in range(blocks):
                for arm in rng.permutation(ARMS).tolist():
                    readings=[]
                    def sample():
                        while not stop.wait(.05):
                            w=power()
                            if w is not None:readings.append((time.perf_counter(),w))
                    stop=threading.Event();worker=threading.Thread(target=sample,daemon=True)
                    torch.cuda.synchronize()
                    worker.start();t0=time.perf_counter();e0=energy();w0=power();calls=0
                    while True:
                        for _ in range(4):y=models[arm](xs[b])
                        calls+=4;torch.cuda.synchronize()
                        if time.perf_counter()-t0>=block_s:break
                    e1=energy();w1=power();t1=time.perf_counter();stop.set();worker.join()
                    points=[p for p in readings if t0<p[0]<t1]
                    if w0 is not None and w1 is not None:points=[(t0,w0)]+points+[(t1,w1)]
                    joules=None;kind='unavailable'
                    if e0 is not None and e1 is not None and e1>e0:
                        joules=(e1-e0)/1000;kind='NVML hardware total energy delta'
                    elif len(points)>=3 and w0 is not None and w1 is not None:
                        joules=sum((t-s)*.5*(v+w) for (s,v),(t,w) in zip(points,points[1:]));kind='trapezoidal board power'
                    sig=float(y.sum().item());assert math.isfinite(sig)
                    rows.append(dict(batch=b,block=block,arm=arm,seconds=t1-t0,calls=calls,images=calls*b,
                        gpu_board_j=joules,method=kind,raw_mJ=[e0,e1],power_samples=[(t-t0,w) for t,w in points],
                        output_sum=sig))
    result=dict(info=info,rows=rows)
    Path('energy.json').write_text(json.dumps(result,allow_nan=False))
    return result
