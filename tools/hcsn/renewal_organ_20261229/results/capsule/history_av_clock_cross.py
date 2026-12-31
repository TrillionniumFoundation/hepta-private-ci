"""Cross-check all synthetic terminal24 clocks against independently quantized field tables."""
from pathlib import Path
import sys, hashlib, json, importlib.util, os
os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np

HERE=Path(__file__).resolve().parent

def module(name,pin):
    f=HERE/name
    if hashlib.sha256(f.read_bytes()).hexdigest()!=pin:raise ValueError(name)
    s=importlib.util.spec_from_file_location(f.stem,f)
    m=importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m
driver=module("history_av_clock_event.py","5f6855c922bc5b4c824c66e9c4f36bb360231a28fbf6f24c0da8822d66fb815f")
poly=module("history_av_clock_poly.py","b893c8990b9171b54c198e4c79fe8b6f6f5594e1b7d305acd404e30c495010bc")

def fixed(lib,out):
    n=driver.Native(lib)
    aggregate={}
    for key,items in driver.model.synthetic(driver.HOLD,512,True).items():
        symbols=driver.model.symbols(items)
        pred=hashlib.sha256()
        for s in symbols:
            actual=n.fields(s[None])[...,3]
            pred.update(actual.astype("<i2").tobytes())
        ref=poly.direct(symbols)
        driver.need(pred.hexdigest()==hashlib.sha256(ref.astype("<i2").tobytes()).hexdigest())
        aggregate[key]=dict(scalars=int(ref.size),q12_sha256=pred.hexdigest())
    driver.model.emit(out,dict(receipt=n.receipt(),groups=aggregate,synthetic_only=True))

if __name__=="__main__":fixed(Path(sys.argv[1]),Path(sys.argv[2]))
