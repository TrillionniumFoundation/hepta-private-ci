#!/usr/bin/env python3
"""Original Rust differential and bounded ABI checks for tabular statistics."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import itertools
import json
from pathlib import Path
import random
import struct
import subprocess
import time
import traceback

from tabular_statistics_original import ROOT, build_original, require, sha

INVALID,SHORT=0xFFFFFFFF,0xFFFFFFFE
MINIMUM,MAXIMUM=-(1<<63),(1<<63)-1
MASK=(1<<64)-1
GUARD=bytes(range(1,34))
LIMIT=1_000_000

def frame(op,count,total,minimum,maximum,sample=0):
    bits=total&((1<<128)-1)
    return struct.pack('<9Q',1,op,count,bits&MASK,bits>>64,minimum&MASK,maximum&MASK,sample&MASK,0)

def trace(values):
    count,total,minimum,maximum=0,0,0,0
    for sample in values:
        yield frame(0,count,total,minimum,maximum,sample)
        minimum=min(minimum,sample) if count else sample
        maximum=max(maximum,sample) if count else sample
        count+=1;total+=sample
    if count:yield frame(1,count,total,minimum,maximum)

def corpus(work):
    path=work/'original-input.bin'
    groups=[];count=0
    with path.open('xb') as output:
        def add(label,frames):
            nonlocal count
            start=count
            for raw in frames:
                require(len(raw)==72,'corpus frame size');output.write(raw);count+=1
            groups.append({'name':label,'first':start,'count':count-start})
        edge=(MINIMUM,MINIMUM+1,-(1<<32),-1,0,1,1<<32,MAXIMUM-1,MAXIMUM)
        for length in (1,2,3):
            add('all-signed-boundary-prefixes-'+str(length),itertools.chain.from_iterable(trace(v) for v in itertools.product(edge,repeat=length)))
        for length in (2,3,7,32,33,127,1024,4096):
            for value in (MINIMUM,-1,0,1,MAXIMUM):add('repeated-'+str(length)+'-'+str(value),trace(itertools.repeat(value,length)))
            add('alternating-extremes-'+str(length),trace(MINIMUM if i%2 else MAXIMUM for i in range(length)))
        rng=random.Random(0x544142554C4152)
        for index in range(256):
            length=rng.randrange(1,66)
            values=[rng.choice(edge) if index%2 else rng.randrange(MINIMUM,MAXIMUM+1) for _ in range(length)]
            add('random-real-prefix-'+str(index),trace(values))
        for n in (1,2,3,4,7,16,1023,1024,65535,100000,LIMIT):
            values=[]
            for lower,upper in ((MINIMUM,MAXIMUM),(-3,2),(-2,3),(-1,0),(0,1),(MINIMUM,MINIMUM+1),(MAXIMUM-1,MAXIMUM)):
                for left in sorted({0,1,n//2,max(0,n-1),n}):
                    if left<=n:
                        total=left*lower+(n-left)*upper
                        minimum=lower if left else upper
                        maximum=upper if left<n else lower
                        values.append(frame(1,n,total,minimum,maximum))
            add('possible-population-final-'+str(n),values)
        small=count
        pattern=(MINIMUM,MAXIMUM,-1,1,0)
        add('one-million-actual-sequential-updates-and-final',trace(pattern[i%len(pattern)] for i in range(LIMIT)))
    return path,count,small,groups

class Probe:
    def __init__(self,library,symbol):
        self.handle=ctypes.CDLL(str(library));self.function=getattr(self.handle,symbol)
        self.function.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3
        self.function.restype=ctypes.c_uint64

    def call(self,raw,expected,status,capacity=64,work_size=64,fill=0xA5):
        buffers=[bytearray(GUARD+body+GUARD) for body in (raw,bytes([fill])*capacity,bytes([fill^0xFF])*work_size)]
        before=tuple(bytes(b) for b in buffers)
        arrays=[(ctypes.c_ubyte*len(b)).from_buffer(b) for b in buffers]
        pointers=[ctypes.cast(ctypes.byref(a,len(GUARD)),ctypes.c_void_p) for a in arrays]
        returned=self.function(pointers[0],len(raw),pointers[1],capacity,pointers[2],work_size)
        require(returned==status,f'native statistics status {returned} differs from {status}')
        require(bytes(buffers[0])==before[0],'native statistics changed input or input guards')
        wanted=bytearray(before[1])
        if expected is not None:wanted[len(GUARD):len(GUARD)+len(expected)]=expected
        require(buffers[1]==wanted,'native statistics output/guard differs')
        if returned in (INVALID,SHORT):require(bytes(buffers[2])==before[2],'statistics wrote workspace on refusal')
        else:
            require(buffers[2][:len(GUARD)]==before[2][:len(GUARD)] and buffers[2][len(GUARD)+64:]==before[2][len(GUARD)+64:],'native statistics workspace boundary changed')
        return bytes(buffers[1][len(GUARD):len(GUARD)+64]) if returned==64 else returned

def malformed_cases():
    base=frame(1,2,-1,-1,0)
    bad=[base[:length] for length in range(72)]+[base+b'\0',base+b'\0'*8]
    for offset,value in ((0,0),(0,2),(0,MASK),(8,2),(16,LIMIT+1),(16,MASK),(56,1),(64,1)):
        raw=bytearray(base);struct.pack_into('<Q',raw,offset,value);bad.append(bytes(raw))
    bad.extend((frame(1,0,0,0,0),frame(0,LIMIT,0,0,0),frame(0,0,1,0,0),frame(0,0,0,1,0),frame(0,0,0,0,1),frame(1,1,0,1,-1),frame(1,1,MAXIMUM+1,MINIMUM,MAXIMUM),frame(1,1,MINIMUM-1,MINIMUM,MAXIMUM),frame(1,2,5,0,1),frame(1,2,-5,-1,0),frame(1,1,(1<<127)-1,MINIMUM,MAXIMUM),frame(1,1,-(1<<127),MINIMUM,MAXIMUM)))
    # Keep the original malformed corpus as a byte-identical prefix. These
    # states violate the exact sum bound even when rounding hides the excess.
    for count in (2,3,4,7,LIMIT-1,LIMIT):
        for boundary in (MINIMUM,-2,-1,0,1,2,MAXIMUM):
            for displacement in (-1,1):
                total=count*boundary+displacement
                bad.append(frame(1,count,total,boundary,boundary))
                if count<LIMIT:
                    for sample in (MINIMUM,-1,0,1,MAXIMUM):
                        bad.append(frame(0,count,total,boundary,boundary,sample))
    return bad

QUALIFICATION_PATHS = (
    'codex-rs/hepta-bellman-operator/src/learned.rs',
    'codex-rs/hepta-bellman-operator/src/learned_tests.rs',
    'codex-rs/hepta-bellman-operator/src/loaded.rs',
    'codex-rs/hepta-bellman-operator/src/loaded_tests.rs',
    'codex-rs/hepta-bellman-operator/src/learned_strict.rs',
    'codex-rs/hepta-bellman-operator/src/dataset_bound.rs',
    'codex-rs/hepta-agentd/src/cognitive_ranker.rs',
    'codex-rs/hepta-bellman-operator/src/learned_statistics_native.rs',
    'codex-rs/hepta-bellman-operator/src/learned_statistics_native_tests.rs',
    'codex-rs/utils/hia-native/src/tabular_statistics.rs',
    'hia/tests/tabular_statistics_original.py',
    'hia/tests/fixtures/tabular_statistics/learned.rs.txt',
    'hia/tests/test_tabular_statistics_abi.py',
    'codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs',
    'codex-rs/hepta-bellman-operator/src/owner_terminal.rs',
    'codex-rs/hepta-bellman-operator/src/world_model.rs',
    'codex-rs/hepta-bellman-operator/src/world_model_tests.rs',
    'codex-rs/hepta-bellman-operator/src/world_model_statistics_native.rs',
    'codex-rs/hepta-bellman-operator/src/world_model_statistics_native_tests.rs',
)

def current_sources(source, report):
    contract_path = ROOT / "hia/tabular_statistics.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require(contract["schema"] == "codex.hia.tabular-statistics-buffer-contract.v1"
            and contract["source_bytes"] == source.stat().st_size
            and contract["source_sha256"] == sha(source), "current numeric kernel/contract differs")
    rows = contract.get("qualification_sources")
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows)
            and [row.get("path") for row in rows] == list(QUALIFICATION_PATHS),
            "current numerical source inventory differs")
    bound = {str(contract_path): sha(contract_path)}
    for row in rows:
        require(type(row) is dict and set(row) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"})
                and type(row["bytes"]) is int, "qualification source fields differ")
        path = ROOT / row["path"]
        require(path.is_file() and not path.is_symlink(), "qualification source must be regular")
        raw = path.read_bytes()
        require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
                "current statistics qualification source changed: " + row["path"])
        if "git_blob" in row:
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(blob == row["git_blob"], "qualification Git blob differs: " + row["path"])
        bound[str(path)] = row["sha256"]
    require(json.loads((ROOT / "hia/toolchain.json").read_bytes())["revision"]
            == contract["hepta_revision"] == "dc7c2d68440cc030426054e19665b6f20a85290a"
            and json.loads((ROOT / "hia/toolchain.json").read_bytes())["bootstrap_sha256"]
            == "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a", "current numeric integration/compiler binding differs")
    report["current_qualification_sources"] = rows
    return bound

def run(args):
    started=time.monotonic();report_path=args.report.resolve()
    require(not report_path.exists(),'statistics report already exists')
    work=report_path.parent/(report_path.stem+'-work');work.mkdir(parents=True,exist_ok=False)
    report={'schema':'codex.hia.tabular-statistics-abi.v1','passed':False,'production_admission':False,'whole_product_qualified':False,'original_cases':0,'native_calls':0,'malformed_cases':0,'concurrent_calls':0,'native_sample_limit_updates':0,'failed':0,'skipped':0,'scope':'Original bounded signed i128 cell accumulation, min/max and ties-to-even mean; identities, evidence digests and authoritative writers remain in the existing consumer.'}
    try:
        source=ROOT/'hia/tabular_statistics.hepta'
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs,recheck_inputs
            directory=args.library_dir.resolve()
            native_inputs(directory/'network_host.so',ROOT/'hia/network_host.hepta',args.build_profile,report)
            library=directory/'libcodex_hia_tabular_statistics.so'
            build=json.loads((directory/'build.json').read_bytes());component=build['modules']['tabular_statistics']
            require(component['source_sha256']==sha(source) and component['codex_link_abi']['library_sha256']==sha(library),'statistics native source/link differs')
            symbol='codex_hia_tabular_statistics';report['production_admission']=True
        else:
            library=args.development_library.resolve();symbol=args.development_symbol
            report['development_scope']='Isolated numerical native differential; full product and owner qualification are separate.'
        bound={str(p):sha(p) for p in (source,library,Path(__file__).resolve(),ROOT/'hia/tests/tabular_statistics_original.py')}
        bound.update(current_sources(source,report))
        report['source_and_library']=bound
        binary,oracle_inputs=build_original(work/'oracle',report)
        input_path,count,small,groups=corpus(work)
        expected_path=work/'original-output.bin'
        with input_path.open('rb') as incoming,expected_path.open('xb') as output:
            original=subprocess.run([str(binary)],stdin=incoming,stdout=output,stderr=subprocess.PIPE,timeout=120)
        (work/'original.stderr').write_bytes(original.stderr)
        require(original.returncode==0 and expected_path.stat().st_size==count*64,'original numeric differential output incomplete')
        report.update(reference_cases=count,small_boundary_cases=small,corpus_groups=groups,input_sha256=sha(input_path),original_output_sha256=sha(expected_path))
        probe=Probe(library,symbol)
        actual_path=work/'native-output.bin'
        with input_path.open('rb') as incoming,expected_path.open('rb') as expected,actual_path.open('xb') as actual:
            for index in range(count):
                raw=incoming.read(72);reply=expected.read(64)
                require(len(raw)==72 and len(reply)==64,'retained differential row truncated')
                report['current_index']=index
                native=probe.call(raw,reply,64,80,80,index%256)
                actual.write(native);report['native_calls']+=1;report['original_cases']+=1
                if index<small:
                    probe.call(raw,reply,64,64,64,0);report['native_calls']+=1
                elif index<small+LIMIT:report['native_sample_limit_updates']+=1
            require(not incoming.read(1) and not expected.read(1),'differential corpus has unexpected trailing bytes')
        report['native_output_sha256']=sha(actual_path)
        require(report['native_output_sha256']==report['original_output_sha256'],'entire original/native numerical trace differs')
        require(report['native_sample_limit_updates']==LIMIT,'million-sample boundary was not actually executed')
        report.pop('current_index',None)
        for raw in (frame(0,0,0,0,0,MINIMUM),frame(1,1,MAXIMUM,MAXIMUM,MAXIMUM),frame(1,LIMIT,-200000,MINIMUM,MAXIMUM)):
            for length in (0,1,7,63):
                probe.call(raw,None,SHORT,length,64);probe.call(raw,None,SHORT,64,length);report['native_calls']+=2
        malformed=malformed_cases()
        for raw in malformed:
            for capacity in (0,80):probe.call(raw,None,INVALID,capacity,80);report['native_calls']+=1
        report['malformed_cases']=len(malformed)
        with input_path.open('rb') as incoming,expected_path.open('rb') as expected:
            parallel=[(incoming.read(72),expected.read(64)) for _ in range(64)]
        def concurrent(pair):return probe.call(pair[0],pair[1],64,80,80,0x5A)
        with ThreadPoolExecutor(max_workers=8) as pool:
            require(len(list(pool.map(concurrent,parallel)))==64,'concurrent native arithmetic incomplete')
        report['concurrent_calls']=64;report['native_calls']+=64
        require(all(sha(path)==value for path,value in {**bound,**oracle_inputs}.items()),'numeric source, reference, compiler or machine code changed')
        if args.library_dir is not None:require(recheck_inputs(report),'native build inputs changed')
        report['evidence_files']=[{'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)} for p in (input_path,expected_path,actual_path)]
        report['passed']=True
    except Exception:
        report['failed']+=1;report['error']=traceback.format_exc()
    report['elapsed_seconds']=time.monotonic()-started
    report_path.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps(report,indent=2,sort_keys=True))
    return 0 if report['passed'] else 1

if __name__=='__main__':
    parser=argparse.ArgumentParser();group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--library-dir',type=Path);group.add_argument('--development-library',type=Path)
    parser.add_argument('--development-symbol',default='f0');parser.add_argument('--build-profile',default='current-locked')
    parser.add_argument('--report',type=Path,required=True)
    raise SystemExit(run(parser.parse_args()))
