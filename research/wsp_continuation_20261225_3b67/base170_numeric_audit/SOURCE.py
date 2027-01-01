"""One source-bound sequential numeric audit; no model or GPU execution."""
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[_key]='1'
import argparse
import collections
import datetime
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time


def need(value,code):
    if not value:raise RuntimeError(code)


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def identity(s):
    return {k:str(getattr(s,k)) for k in ('st_dev','st_ino','st_mode','st_nlink','st_uid','st_gid','st_size','st_mtime_ns','st_ctime_ns')}


def rational(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'display_float':float(x)}


def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,'JSON_DUPLICATE_KEY');out[k]=v
    return out


def half_scaled(word):
    exponent=(word>>10)&31;fraction=word&1023
    if exponent==31:return None
    magnitude=fraction if exponent==0 else (1024+fraction)<<(exponent-1)
    return -magnitude if word&32768 else magnitude


def finite_summary(count,sum_exact,sumsq_exact,low,high,minimum_nonzero):
    if not count:return {'population':'FINITE_VALUES_ONLY','count':0,'mean':None,'mean_square':None,'RMS':None,'standard_deviation':None,'min':None,'max':None,'minimum_nonzero_absolute':None,'maximum_absolute_over_RMS':None}
    mean=sum_exact/count;ms=sumsq_exact/count;variance=ms-mean*mean
    need(variance>=0,'NEGATIVE_EXACT_VARIANCE')
    rms=math.sqrt(float(ms));maxabs=max(abs(low),abs(high))
    return {'population':'FINITE_VALUES_ONLY','count':count,'mean':rational(mean),'mean_square':rational(ms),
            'RMS':rms,'standard_deviation':math.sqrt(float(variance)),
            'min':rational(low),'max':rational(high),
            'minimum_nonzero_absolute':None if minimum_nonzero is None else rational(minimum_nonzero),
            'maximum_absolute_over_RMS':None if not rms else float(maxabs)/rms}


def half_summary(np,hist,scaled):
    used=np.flatnonzero(hist).tolist()
    finite_words=[w for w in used if scaled[w] is not None]
    n=sum(int(hist[w]) for w in finite_words)
    total=int(hist.sum(dtype=np.int64))
    positive_inf=int(hist[0x7c00]);negative_inf=int(hist[0xfc00])
    nan=sum(int(hist[w]) for w in used if ((w>>10)&31)==31 and (w&1023)!=0)
    zeros=int(hist[0])+int(hist[0x8000])
    subnormal=sum(int(hist[w]) for w in finite_words if ((w>>10)&31)==0 and (w&1023)!=0)
    sum_integer=sum(int(hist[w])*scaled[w] for w in finite_words)
    sumsq_integer=sum(int(hist[w])*scaled[w]*scaled[w] for w in finite_words)
    values=[scaled[w] for w in finite_words]
    nonzero=[abs(v) for v in values if v]
    need(n+nan+positive_inf+negative_inf==total,'HALF_COUNT_PARTITION')
    summary=finite_summary(n,F(sum_integer,2**24),F(sumsq_integer,2**48),
                          F(min(values),2**24) if values else None,
                          F(max(values),2**24) if values else None,
                          F(min(nonzero),2**24) if nonzero else None)
    return {'elements':total,'finite':n,'NaN':nan,'positive_infinity':positive_inf,'negative_infinity':negative_inf,
            'positive_zero':int(hist[0]),'negative_zero':int(hist[0x8000]),'zero':zeros,
            'subnormal_nonzero':subnormal,'distinct_stored_words':len(used),
            'stored_exponent_counts':[int(v) for v in hist.reshape(2,32,1024).sum(axis=(0,2),dtype=np.int64)],
            'exact_finite_sum_scaled_2p24':str(sum_integer),
            'exact_finite_sum_squares_scaled_2p48':str(sumsq_integer),'statistics':summary}


def temperature_summary(raw):
    need(len(raw)==12,'TEMPERATURE_BYTES')
    words=struct.unpack('<3I',raw);values=struct.unpack('<3f',raw)
    finite=[F(v) for v in values if math.isfinite(v)]
    nonzero=[abs(v) for v in finite if v]
    return {'elements':3,'finite':len(finite),'NaN':sum(math.isnan(v) for v in values),
            'positive_infinity':sum(v==math.inf for v in values),'negative_infinity':sum(v==-math.inf for v in values),
            'positive_zero':sum(w==0 for w in words),'negative_zero':sum(w==0x80000000 for w in words),
            'zero':sum(v==0 for v in values),'raw_words_hex':[format(w,'08x') for w in words],
            'values':[v if math.isfinite(v) else None for v in values],
            'statistics':finite_summary(len(finite),sum(finite,F(0)),sum((v*v for v in finite),F(0)),
                min(finite) if finite else None,max(finite) if finite else None,min(nonzero) if nonzero else None)}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--protocol',type=Path,required=True);ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args();start=time.monotonic();cpu=time.process_time()
    protocol_raw=args.protocol.read_bytes();p=json.loads(protocol_raw,object_pairs_hook=unique)
    need(pin(Path(__file__).read_bytes())==p['source'],'FROZEN_SOURCE')
    args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    report={'schema':'hepta.base170.numeric-audit.v1','status':'running','protocol':pin(protocol_raw),'source':p['source'],
            'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'model_calls':0,'GPU_calls':0,'gradient_calls':0,'parameter_writes':0,'new_model_copy_bytes':0,
            'semantic_defect_diagnosis':False,'quality_improvement_claim':False,'tensors':[]}
    fd=None
    def timed_out(_signum,_frame):raise RuntimeError('AUDIT_WALL_LIMIT')
    signal.signal(signal.SIGALRM,timed_out);signal.alarm(p['wall_seconds'])
    resource.setrlimit(resource.RLIMIT_CPU,(p['CPU_seconds'],p['CPU_seconds']+1))
    resource.setrlimit(resource.RLIMIT_FSIZE,(p['output_cap_bytes'],p['output_cap_bytes']))
    try:
        available=sorted(os.sched_getaffinity(0));need(available,'CPU_AFFINITY')
        os.sched_setaffinity(0,{available[0]})
        import numpy as np
        report['environment']={'python':sys.version,'executable':sys.executable,'NumPy':np.__version__,
                               'affinity':sorted(os.sched_getaffinity(0)),'thread_env':{k:os.environ[k] for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')},
                               'torch_imported':'torch' in sys.modules}
        need(not report['environment']['torch_imported'],'UNEXPECTED_TORCH_IMPORT')
        scaled=[half_scaled(w) for w in range(65536)]
        for w,x in enumerate(scaled):
            reference=struct.unpack('<e',struct.pack('<H',w))[0]
            need((x is None)==(not math.isfinite(reference)),'HALF_CLASSIFICATION')
            if x is not None:need(float(x)*2**-24==reference,'HALF_EXACT_DECODE')
        probe=np.arange(65536,dtype='<u2')
        need(np.all(np.bincount(probe,minlength=65536)==1),'HISTOGRAM_QUALIFICATION')
        del probe
        report['format_qualification']={'all_binary16_words':65536,'integer_decode_matches_struct':True,'bincount_coverage':True,'model_calls':0}
        target=p['input'];flags=os.O_RDONLY|os.O_NOFOLLOW|os.O_NOATIME
        fd=os.open(target['path'],flags);before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_uid==target['uid'] and before.st_size==target['bytes'],'INPUT_FILE_IDENTITY')
        need((stat.S_IMODE(before.st_mode)&0o022)==0,'INPUT_WRITE_PERMISSIONS')
        report['input_before']=identity(before);report['input_path']=target['path']
        whole=hashlib.sha256();read_bytes=0
        def read_exact(n):
            nonlocal read_bytes
            chunks=[];remaining=n
            while remaining:
                block=os.read(fd,remaining);need(block,'EARLY_EOF');chunks.append(block);remaining-=len(block)
            raw=b''.join(chunks);whole.update(raw);read_bytes+=len(raw)
            need(read_bytes<=target['bytes'],'INPUT_EXTENT');return raw
        length_raw=read_exact(8);header_length=struct.unpack('<Q',length_raw)[0]
        need(0<header_length<=p['header_cap_bytes'],'HEADER_EXTENT')
        header_raw=read_exact(header_length)
        header=json.loads(header_raw,object_pairs_hook=unique,parse_constant=lambda _:need(False,'HEADER_NONFINITE'))
        need(type(header) is dict,'HEADER_OBJECT')
        specs=[]
        for name,spec in header.items():
            if name=='__metadata__':continue
            need(type(name) is str and type(spec) is dict,'TENSOR_DESCRIPTOR')
            need(set(spec)=={'dtype','shape','data_offsets'},'TENSOR_FIELDS')
            dtype,shape,offsets=spec['dtype'],spec['shape'],spec['data_offsets']
            need(dtype in ('F16','F32') and type(shape) is list and all(type(n) is int and n>0 for n in shape),'TENSOR_DTYPE_SHAPE')
            need(type(offsets) is list and len(offsets)==2 and all(type(n) is int and n>=0 for n in offsets),'TENSOR_OFFSETS')
            count=math.prod(shape);width=2 if dtype=='F16' else 4
            need(offsets[1]-offsets[0]==count*width,'TENSOR_LENGTH')
            if dtype=='F32':need(name=='temperature' and shape==[3],'ONLY_TEMPERATURE_F32')
            specs.append({'name':name,**spec,'elements':count,'bytes':count*width})
        specs.sort(key=lambda x:x['data_offsets'][0]);cursor=0
        for spec in specs:
            need(spec['data_offsets'][0]==cursor,'NONCONTIGUOUS_TENSOR_LAYOUT');cursor=spec['data_offsets'][1]
        need(len(specs)==170 and collections.Counter(s['dtype'] for s in specs)=={'F16':169,'F32':1},'TENSOR_CARDINALITY')
        need(sum(s['elements'] for s in specs)==321908998,'SCALAR_CARDINALITY')
        need(8+header_length+cursor==target['bytes'],'WHOLE_LAYOUT_EXTENT')
        report['header']={'bytes':header_length,'sha256':hashlib.sha256(header_raw).hexdigest(),'validated_all_descriptors_before_payload':True,'tensors':170,'F16_tensors':169,'F32_tensors':1,'total_scalars':321908998,'parameter_scalars_excluding_temperature':321908995}
        for spec in specs:
            tensor_hash=hashlib.sha256();remaining=spec['bytes'];hist=np.zeros(65536,dtype=np.int64) if spec['dtype']=='F16' else None
            temperature_raw=None
            while remaining:
                raw=read_exact(min(remaining,p['chunk_bytes']));remaining-=len(raw);tensor_hash.update(raw)
                if hist is None:temperature_raw=raw
                else:hist+=np.bincount(np.frombuffer(raw,dtype='<u2'),minlength=65536)
            detail=temperature_summary(temperature_raw) if hist is None else half_summary(np,hist,scaled)
            need(detail['elements']==spec['elements'],'TENSOR_COUNT_CHECK')
            report['tensors'].append({**spec,'sha256':tensor_hash.hexdigest(),**detail})
            del raw,hist
        need(not os.read(fd,1),'TRAILING_BYTES')
        after=os.fstat(fd);path_after=os.stat(target['path'],follow_symlinks=False)
        report['input_after']=identity(after);report['input_path_after']=identity(path_after)
        report['stable_descriptor_and_path']=identity(before)==identity(after)==identity(path_after)
        report['whole_input']={'bytes':read_bytes,'sha256':whole.hexdigest(),'one_sequential_payload_pass':True,'extra_full_hash_passes':0}
        need(report['stable_descriptor_and_path'],'SOURCE_CHANGED_DURING_AUDIT')
        need(read_bytes==target['bytes'] and whole.hexdigest()==target['sha256'],'SOURCE_CONTENT_IDENTITY')
        totals={k:sum(t[k] for t in report['tensors']) for k in ('elements','finite','NaN','positive_infinity','negative_infinity','zero','positive_zero','negative_zero')}
        report['totals']=totals
        report['numeric_health']='ALL_FINITE' if totals['finite']==totals['elements'] else 'NONFINITE_WORDS_PRESENT'
        report['status']='completed_source_bound_numeric_audit'
    except BaseException as error:
        report['status']='failed';report['error_type']=type(error).__name__;report['error_code']=str(error)[:200]
        raise
    finally:
        if fd is not None:os.close(fd)
        signal.alarm(0)
        report['CPU_seconds_before_result']=time.process_time()-cpu
        report['wall_seconds_before_result']=time.monotonic()-start
        report['maximum_RSS_KiB']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        need(len(raw)<=p['output_cap_bytes'],'OUTPUT_EXTENT')
        with (args.output/'RESULT.json').open('xb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        terminal={'status':report['status'],'result':pin(raw),'CPU_seconds_including_result':time.process_time()-cpu,
                  'wall_seconds_including_result':time.monotonic()-start,'maximum_RSS_KiB':report['maximum_RSS_KiB']}
        print(json.dumps(terminal,sort_keys=True),flush=True)


if __name__=='__main__':main()
