"""Record full native forward attempts; failures never disappear on rerun."""
import argparse
import ctypes
import fcntl
import hashlib
import json
import os
import platform
import struct
import sys
import time
import traceback
from pathlib import Path
import numpy as np
from profile import *
from reference import source_parameters, integer_reference, float_reference


def digest(data):return hashlib.sha256(data).hexdigest()
def encode(words):return struct.pack('<'+'q'*len(words),*words)


class Native:
    def __init__(self,path,expected):
        data=path.read_bytes()
        if digest(data)!=expected:raise ValueError('artifact digest mismatch')
        self.fd=os.memfd_create('hcsn-event-stem',os.MFD_ALLOW_SEALING)
        view=memoryview(data)
        while view:
            written=os.write(self.fd,view)
            if written<=0:raise OSError('short sealed artifact write')
            view=view[written:]
        fcntl.fcntl(self.fd,getattr(fcntl,'F_ADD_SEALS',1033),15)
        if fcntl.fcntl(self.fd,getattr(fcntl,'F_GET_SEALS',1034))!=15:raise RuntimeError('unsealed artifact')
        self.lib=ctypes.CDLL(f'/proc/self/fd/{self.fd}')
        self.fn=self.lib.event_forward
        self.fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        self.fn.restype=ctypes.c_uint64

    def call(self,request,output_size=OUTPUT_WORDS*8):
        inp=(ctypes.c_ubyte*len(request)).from_buffer_copy(request)
        out=(ctypes.c_ubyte*output_size).from_buffer_copy(b'\xa5'*output_size)
        cpu=time.process_time_ns();wall=time.perf_counter_ns()
        status=self.fn(inp,len(request),out,output_size)
        costs={'native_wall_ns':time.perf_counter_ns()-wall,'native_cpu_ns':time.process_time_ns()-cpu}
        if bytes(inp)!=request:raise AssertionError('read-only input changed')
        return status,bytes(out),costs

    def close(self):os.close(self.fd)


def request(parameters,rows,state):
    words=[VERSION,len(rows),D,L,INPUT,HEADS,PARAMETERS,40]+list(parameters)+list(state)
    for reset,features in rows:words += [reset]+list(features)
    return encode(words)


def decode(output,n):
    values=struct.unpack('<'+'q'*OUTPUT_WORDS,output);events=[]
    for t in range(n):
        at=HEADER_WORDS+t*TRACE_WORDS
        stations=[list(values[at+i*D:at+(i+1)*D]) for i in range(L*len(STATIONS))]
        hp=at+L*D*len(STATIONS)
        events.append((stations,list(values[hp:hp+D]),list(values[hp+D:hp+D+HEADS])))
    return events,list(values[-STATE_WORDS:])


def compare(qtrace,qstate,native,real,realstate):
    nt,ns=native
    if (qtrace,qstate)!=(nt,ns):
        for t,(q,n) in enumerate(zip(qtrace,nt)):
            if q!=n:
                for station,(qa,na) in enumerate(zip(q[0],n[0])):
                    if qa!=na:
                        i=next(i for i,(x,y) in enumerate(zip(qa,na)) if x!=y)
                        raise AssertionError(f'bit mismatch event={t} station={station} coordinate={i} expected={qa[i]} actual={na[i]}')
                raise AssertionError(f'bit mismatch event={t} hidden or head')
        raise AssertionError('final state bit mismatch')
    maxima={name:0.0 for name in STATIONS};maxima.update(hidden=0.,heads=0.,state=0.)
    max_ratio=0.;budgets=error_budget(len(nt))
    for t,(observed,ref) in enumerate(zip(nt,real)):
        for s,(q,r) in enumerate(zip(observed[0],ref[0])):
            name=STATIONS[s%len(STATIONS)];bound=min(budgets[t]['layers'][s//len(STATIONS)][name],EMPIRICAL_ABSOLUTE_TARGET)
            err=float(np.max(np.abs(np.asarray(q,dtype=np.float64)/Q-r)))
            maxima[name]=max(maxima[name],err);max_ratio=max(max_ratio,err/bound)
            if err>bound:raise AssertionError(f'F64 station exceeded: event={t} station={s} error={err} bound={bound}')
        for index,name in ((1,'hidden'),(2,'heads')):
            err=float(np.max(np.abs(np.asarray(observed[index],dtype=np.float64)/Q-ref[index])))
            bound=min(budgets[t][name],EMPIRICAL_ABSOLUTE_TARGET);maxima[name]=max(maxima[name],err);max_ratio=max(max_ratio,err/bound)
            if err>bound:raise AssertionError(f'F64 {name} error={err} bound={bound}')
    maxima['state']=float(np.max(np.abs(np.asarray(ns,dtype=np.float64)/Q-realstate)))
    return {'max_absolute_errors':maxima,'maximum_effective_acceptance_ratio':max_ratio,'bitexact_scalar_checks':len(nt)*TRACE_WORDS+STATE_WORDS}


def cases():
    # Fixed deterministic inputs; no measurements influence the vectors.
    output=[]
    for n in (1,4,16):
        rows=[]
        for t in range(n):
            features=[quantize(.7*math_sin((t+1)*(j+3)*.37)+.15*math_sin((j+1)*.91)) for j in range(INPUT)]
            rows.append((int(t==8),features))
        output.append((f'mixed_{n}',rows,[quantize((i%17)/16) for i in range(STATE_WORDS)]))
    output.append(('alternating_16',[(0,[Q if (j+t)%2 else -Q for j in range(INPUT)]) for t in range(16)],[Q//2]*STATE_WORDS))
    for n in (1,4,16):
        output.append((f'zero_{n}',[(int(t==8),[0]*INPUT) for t in range(n)],[0]*STATE_WORDS))
    for k in (2,8,16,24,32,40):
        amplitude=Q//(1<<k)
        output.append((f'low_energy_2m{k}',[(0,[amplitude if (j+t)%2 else -amplitude for j in range(INPUT)]) for t in range(16)],[Q]*STATE_WORDS))
    mixed=[(int(t==8),[0]*INPUT if t%2==0 else [Q if j%2 else -Q for j in range(INPUT)]) for t in range(16)]
    output.append(('mixed_zero_nonzero',mixed,[Q//2]*STATE_WORDS))
    return output


def math_sin(x):
    import math
    return math.sin(x)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--artifact',type=Path,required=True)
    parser.add_argument('--receipt',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--resource-evidence',type=Path,required=True);args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False);started=time.time();records=[];native=None
    def record(row):
        records.append(row)
        with (args.output/'cases.jsonl').open('a') as f:f.write(json.dumps(row,sort_keys=True)+'\n')
    try:
        build=json.loads(args.receipt.read_text());artifact_hash=digest(args.artifact.read_bytes())
        if artifact_hash!=build['artifact_sha256']:raise ValueError('build receipt mismatch')
        resource=json.loads(args.resource_evidence.read_text())
        floats,params=source_parameters();native=Native(args.artifact,artifact_hash)
        manifest={'profile':PROFILE,'empirical_absolute_target':EMPIRICAL_ABSOLUTE_TARGET,'source_commit':SOURCE_COMMIT,'compiler_commit':COMPILER_COMMIT,
                  'artifact_sha256':artifact_hash,'parameter_q40_sha256':digest(encode(params)),
                  'parameter_f32_sha256':digest(np.asarray(floats,dtype='<f4').tobytes()),
                  'parameter_count':len(params),'resource':resource,'platform':platform.platform(),
                  'python':sys.version,'sources':{f.name:digest(f.read_bytes()) for f in Path(__file__).parent.glob('*.py')}}
        (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
        def valid(label,rows,state,qp=params,fp=floats):
            req=request(qp,rows,state);start=time.perf_counter_ns();costs={}
            try:
                status,out,costs=native.call(req)
                if status:raise AssertionError(f'native refused valid case, status={status}')
                got=decode(out,len(rows));qt,qs=integer_reference(qp,rows,state);rt,rs=float_reference(fp,rows,state)
                facts=compare(qt,qs,got,rt,rs)
                record({'case':label,'ok':True,'input_sha256':digest(req),'output_sha256':digest(out),**costs,**facts,'harness_wall_ns':time.perf_counter_ns()-start})
                return got
            except BaseException:
                record({'case':label,'ok':False,'input_sha256':digest(req),'failure':traceback.format_exc(),**costs,'harness_wall_ns':time.perf_counter_ns()-start})
                (args.output/(label+'.request.bin')).write_bytes(req)
                if 'out' in locals():(args.output/(label+'.output.bin')).write_bytes(out)
                return None
        for label,rows,state in cases():valid(label,rows,state)
        label,rows,state=cases()[2]
        whole=valid('replay_whole',rows,state)
        first=valid('replay_first',rows[:7],state)
        second=valid('replay_second',rows[7:],first[1]) if first else None
        same=whole is not None and second is not None and whole[0][7:]==second[0] and whole[1]==second[1]
        record({'case':'split_call_replay','ok':same})
        _,rows,state=cases()[1];baseline=valid('head_baseline',rows,state)
        for family in FAMILIES:
            qp=list(params);fp=list(floats);at,r,c=layout()['head.'+family];at-=PARAM_START
            qp[at:at+r*c]=[-x for x in qp[at:at+r*c]];fp[at:at+r*c]=[-x for x in fp[at:at+r*c]]
            changed=valid('head_patch_'+family,rows,state,qp,fp)
            if changed and baseline:
                index=FAMILIES.index(family);unaffected=True;different=False
                for base,new in zip(baseline[0],changed[0]):
                    unaffected &= base[:2]==new[:2]
                    for j,(x,y) in enumerate(zip(base[2],new[2])):
                        if index*4<=j<(index+1)*4:different |= x!=y
                        else:unaffected &= x==y
                record({'case':'head_loading_'+family,'ok':bool(unaffected and different)})
        req=request(params,rows,state);words=list(struct.unpack('<'+'q'*(len(req)//8),req))
        invalid=[]
        for name,index,value in (('version',0,VERSION+1),('events',1,17),('width',2,63),('parameter',PARAM_START,9*Q),('state',STATE_START,-1),('reset',EVENT_START,2),('input',EVENT_START+1,Q+1)):
            bad=list(words);bad[index]=value;invalid.append((name,encode(bad),OUTPUT_WORDS*8))
        invalid += [('short',req[:-1],OUTPUT_WORDS*8),('long',req+b'\x00',OUTPUT_WORDS*8),('short_output',req,OUTPUT_WORDS*8-1)]
        for name,raw,extent in invalid:
            status,out,costs=native.call(raw,extent)
            record({'case':'invalid_'+name,'ok':bool(status and out==b'\xa5'*extent),'status':status,'input_sha256':digest(raw),**costs})
    except BaseException:
        record({'case':'harness','ok':False,'failure':traceback.format_exc()})
    finally:
        if native:native.close()
        summary={'ok':bool(records) and all(r['ok'] for r in records),'cases':len(records),'failed':[r['case'] for r in records if not r['ok']],
                 'total_wall_seconds':time.time()-started,'native_wall_ns':sum(r.get('native_wall_ns',0) for r in records),'native_cpu_ns':sum(r.get('native_cpu_ns',0) for r in records),
                 'bitexact_scalar_checks':sum(r.get('bitexact_scalar_checks',0) for r in records)}
        (args.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary))
    return 0 if summary['ok'] else 1


if __name__=='__main__':raise SystemExit(main())
