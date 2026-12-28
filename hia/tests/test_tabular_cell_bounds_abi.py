#!/usr/bin/env python3
"""Native HIA cell predicate against the verbatim original full Rust validator."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import random
import struct
import subprocess
import time
import traceback
from tabular_cell_bounds_original import ROOT, build_original, require, sha
INVALID,SHORT=0xFFFFFFFF,0xFFFFFFFE
MINIMUM,MAXIMUM=-(1<<63),(1<<63)-1
MASK=(1<<64)-1
GUARD=bytes(range(1,34))
LIMIT=1_000_000

def frame(count,minimum,maximum,mean):
    return struct.pack('<6Q',1,count,minimum&MASK,maximum&MASK,mean&MASK,0)

def corpus(work):
    path=work/'original-input.bin';groups=[];count=0
    with path.open('xb') as output:
        def add(label,frames):
            nonlocal count
            start=count
            for raw in frames:
                require(len(raw)==48,'cell-bounds corpus extent');output.write(raw);count+=1
            groups.append({'name':label,'first':start,'count':count-start})
        for n in range(17):
            add('exhaustive-small-'+str(n),(frame(n,a,b,c)for a,b,c in itertools.product(range(-8,9),range(-8,9),range(-9,10))))
        edge=(MINIMUM,MINIMUM+1,-(1<<32),-3,-2,-1,0,1,2,3,1<<32,MAXIMUM-1,MAXIMUM)
        for n in (1,2,3,4,7,65535,65536,100000,LIMIT-1,LIMIT):
            cases=[]
            for lo,hi in itertools.product(edge,repeat=2):
                means=set(edge)
                for total in ((n-1)*lo+hi,lo+(n-1)*hi):
                    bound=round(Fraction(total,n))
                    means.update(v for v in (bound-1,bound,bound+1)if MINIMUM<=v<=MAXIMUM)
                cases.extend(frame(n,lo,hi,m)for m in sorted(means))
            add('signed-boundaries-and-ties-even-'+str(n),cases)
        for n in (0,LIMIT+1,(1<<32)-1,1<<32,MASK):
            add('count-refusal-'+str(n),(frame(n,a,b,c)for a,b,c in itertools.product(edge,repeat=3)))
        rng=random.Random(0x43454C4C424F554E);cases=[]
        for _ in range(8192):
            n=rng.randrange(1,LIMIT+1)
            lo,hi=sorted((rng.randrange(MINIMUM,MAXIMUM+1),rng.randrange(MINIMUM,MAXIMUM+1)))
            means={lo,hi,rng.randrange(MINIMUM,MAXIMUM+1)}
            for total in ((n-1)*lo+hi,lo+(n-1)*hi):
                bound=round(Fraction(total,n))
                means.update(v for v in (bound-1,bound,bound+1)if MINIMUM<=v<=MAXIMUM)
            cases.extend(frame(n,lo,hi,m)for m in sorted(means))
        add('random-full-signed-and-neighbor-boundaries',cases)
    return path,count,count,groups

def malformed_cases():
    base=frame(2,MINIMUM,MAXIMUM,0)
    bad=[base[:n]for n in range(48)]+[base+b'\0',base+b'\0'*8]
    for offset,value in ((0,0),(0,2),(0,MASK),(40,1),(40,MASK)):
        raw=bytearray(base);struct.pack_into('<Q',raw,offset,value);bad.append(bytes(raw))
    return bad

def concurrency_cases(input_path,expected_path,groups):
    # All selected responses come from the unchanged original Rust oracle.
    strata=(
        ('small',4,tuple('exhaustive-small-'+str(n) for n in (2,3,4,7))),
        ('signed-boundaries',6,tuple('signed-boundaries-and-ties-even-'+str(n) for n in (2,3,65535,65536))),
        ('large-count',6,tuple('signed-boundaries-and-ties-even-'+str(n) for n in (100000,LIMIT-1,LIMIT))+('random-full-signed-and-neighbor-boundaries',)),
    )
    by_name={group['name']:group for group in groups}
    require(len(by_name)==len(groups),'duplicate original corpus group')
    parallel=[];selection=[]
    with input_path.open('rb') as incoming,expected_path.open('rb') as expected:
        for stratum,take,names in strata:
            for name in names:
                require(name in by_name,'missing original concurrent group: '+name)
                group=by_name[name];candidates=[]
                incoming.seek(group['first']*48);expected.seek(group['first']*16)
                for offset in range(group['count']):
                    raw=incoming.read(48);reply=expected.read(16)
                    require(len(raw)==48 and len(reply)==16,'original concurrent row truncated')
                    version,count,minimum,maximum,mean,reserved=struct.unpack('<QQqqqQ',raw)
                    require(version==1 and reserved==0 and reply in (struct.pack('<QQ',1,0),struct.pack('<QQ',1,1)),'original concurrent row malformed')
                    if count<2 or minimum>=maximum or reply!=struct.pack('<QQ',1,1):continue
                    if stratum=='signed-boundaries' and minimum!=MINIMUM and maximum!=MAXIMUM:continue
                    candidates.append((group['first']+offset,raw,reply,count,minimum,maximum,mean))
                require(len(candidates)>=take,'insufficient original accepted concurrent rows: '+name)
                for slot in range(take):
                    index,raw,reply,count,minimum,maximum,mean=candidates[slot*(len(candidates)-1)//(take-1)]
                    parallel.append((raw,reply))
                    selection.append({'original_index':index,'group':name,'stratum':stratum,'count':count,'minimum':minimum,'maximum':maximum,'mean':mean,'input_sha256':hashlib.sha256(raw).hexdigest(),'original_response_sha256':hashlib.sha256(reply).hexdigest()})
    require(len(parallel)==64 and len({row['original_index'] for row in selection})==64,'concurrent original selection is incomplete or duplicated')
    return parallel,selection

class Probe:
    def __init__(self,library,symbol):
        self.handle=ctypes.CDLL(str(library));self.function=getattr(self.handle,symbol)
        self.function.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3
        self.function.restype=ctypes.c_uint64

    def call(self,raw,expected,status,capacity=16,work_size=16,fill=0xA5):
        buffers=[bytearray(GUARD+body+GUARD) for body in (raw,bytes([fill])*capacity,bytes([fill^0xFF])*work_size)]
        before=tuple(bytes(b) for b in buffers)
        arrays=[(ctypes.c_ubyte*len(b)).from_buffer(b) for b in buffers]
        pointers=[ctypes.cast(ctypes.byref(a,len(GUARD)),ctypes.c_void_p) for a in arrays]
        returned=self.function(pointers[0],len(raw),pointers[1],capacity,pointers[2],work_size)
        require(returned==status,f'native cell bounds status {returned} differs from {status}')
        require(bytes(buffers[0])==before[0],'native cell bounds changed input or input guards')
        wanted=bytearray(before[1])
        if expected is not None:wanted[len(GUARD):len(GUARD)+len(expected)]=expected
        require(buffers[1]==wanted,'native cell bounds output/guard differs')
        if returned in (INVALID,SHORT):require(bytes(buffers[2])==before[2],'cell bounds wrote workspace on refusal')
        else:
            require(buffers[2][:len(GUARD)]==before[2][:len(GUARD)] and buffers[2][len(GUARD)+16:]==before[2][len(GUARD)+16:],'native cell bounds workspace boundary changed')
        return bytes(buffers[1][len(GUARD):len(GUARD)+16]) if returned==16 else returned

QUALIFICATION_PATHS = (
    'codex-rs/hepta-bellman-operator/src/learned.rs',
    'codex-rs/hepta-bellman-operator/src/learned_tests.rs',
    'codex-rs/hepta-bellman-operator/src/loaded.rs',
    'codex-rs/hepta-bellman-operator/src/loaded_tests.rs',
    'codex-rs/hepta-bellman-operator/src/learned_strict.rs',
    'codex-rs/hepta-bellman-operator/src/dataset_bound.rs',
    'codex-rs/hepta-agentd/src/cognitive_ranker.rs',
    'codex-rs/hepta-bellman-operator/src/learned_cell_bounds_native.rs',
    'codex-rs/hepta-bellman-operator/src/learned_cell_bounds_native_tests.rs',
    'codex-rs/utils/hia-native/src/tabular_cell_bounds.rs',
    'hia/tests/tabular_cell_bounds_original.py',
    'hia/tests/fixtures/tabular_cell_bounds/learned.rs.txt',
    'hia/tests/test_tabular_cell_bounds_abi.py',
)

def current_sources(source, report):
    contract_path = ROOT / "hia/tabular_cell_bounds.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require(contract["schema"] == "codex.hia.tabular-cell-bounds-buffer-contract.v1"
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
                "current numerical qualification source changed: " + row["path"])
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
    require(not report_path.exists(),'cell-bounds report already exists')
    work=report_path.parent/(report_path.stem+'-work');work.mkdir(parents=True,exist_ok=False)
    report={'schema':'codex.hia.tabular-cell-bounds-abi.v1','passed':False,'production_admission':False,'whole_product_qualified':False,'original_cases':0,'native_calls':0,'malformed_cases':0,'concurrent_calls':0,'failed':0,'skipped':0,'scope':'Original full artifact validator on single-cell fixtures; exact count/extrema/mean admission, with identity, evidence, authority, global budgets and writers retained in the real consumer.'}
    try:
        source=ROOT/'hia/tabular_cell_bounds.hepta'
        if args.library_dir is not None:
            from test_network_host_abi import native_inputs,recheck_inputs
            directory=args.library_dir.resolve()
            native_inputs(directory/'network_host.so',ROOT/'hia/network_host.hepta',args.build_profile,report)
            library=directory/'libcodex_hia_tabular_cell_bounds.so'
            build=json.loads((directory/'build.json').read_bytes());component=build['modules']['tabular_cell_bounds']
            require(component['source_sha256']==sha(source) and component['codex_link_abi']['library_sha256']==sha(library),'cell-bounds native source/link differs')
            symbol='codex_hia_tabular_cell_bounds';report['production_admission']=True
        else:
            library=args.development_library.resolve();symbol=args.development_symbol
            report['development_scope']='Isolated numerical native differential; full product and owner qualification are separate.'
        bound={str(p):sha(p) for p in (source,library,Path(__file__).resolve(),ROOT/'hia/tests/tabular_cell_bounds_original.py')}
        bound.update(current_sources(source,report))
        report['source_and_library']=bound
        binary,oracle_inputs=build_original(work/'oracle',report)
        input_path,count,small,groups=corpus(work)
        expected_path=work/'original-output.bin'
        with input_path.open('rb') as incoming,expected_path.open('xb') as output:
            original=subprocess.run([str(binary)],stdin=incoming,stdout=output,stderr=subprocess.PIPE,timeout=120)
        (work/'original.stderr').write_bytes(original.stderr)
        require(original.returncode==0 and expected_path.stat().st_size==count*16,'original numeric differential output incomplete')
        report.update(reference_cases=count,small_boundary_cases=small,corpus_groups=groups,input_sha256=sha(input_path),original_output_sha256=sha(expected_path))
        probe=Probe(library,symbol)
        actual_path=work/'native-output.bin'
        with input_path.open('rb') as incoming,expected_path.open('rb') as expected,actual_path.open('xb') as actual:
            for index in range(count):
                raw=incoming.read(48);reply=expected.read(16)
                require(len(raw)==48 and len(reply)==16,'retained differential row truncated')
                report['current_index']=index
                native=probe.call(raw,reply,16,32,32,index%256)
                actual.write(native);report['native_calls']+=1;report['original_cases']+=1
                if index<small:
                    probe.call(raw,reply,16,16,16,0);report['native_calls']+=1
            require(not incoming.read(1) and not expected.read(1),'differential corpus has unexpected trailing bytes')
        report['native_output_sha256']=sha(actual_path)
        require(report['native_output_sha256']==report['original_output_sha256'],'entire original/native numerical trace differs')
        report.pop('current_index',None)
        for raw in (frame(2,MINIMUM,MAXIMUM,0),frame(1,1,1,1),frame(LIMIT,MINIMUM,MAXIMUM,MINIMUM+1),frame(0,0,0,0)):
            for length in (0,1,7,15):
                probe.call(raw,None,SHORT,length,16);probe.call(raw,None,SHORT,16,length);report['native_calls']+=2
        malformed=malformed_cases()
        for raw in malformed:
            for capacity in (0,32):probe.call(raw,None,INVALID,capacity,32);report['native_calls']+=1
        report['malformed_cases']=len(malformed)
        parallel,selection=concurrency_cases(input_path,expected_path,groups)
        report['concurrent_original_cases']=selection
        def concurrent(pair):return probe.call(pair[0],pair[1],16,32,32,0x5A)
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
