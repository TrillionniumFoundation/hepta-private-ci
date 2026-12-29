"""Compare native Journal exports with full original Rust results and guarded buffers."""
from collections import Counter
from pathlib import Path
import ctypes
import hashlib
import json
import struct
import sys
import time
import traceback
from control_digest_stream_evidence import Evidence

MAX=(1<<64)-1; CAP=1048576; INVALID=0xFFFFFFFF; SHORT=0xFFFFFFFE
GUARD=bytes.fromhex('6e31a9c465e18fd224b705da8cce419f')*2

def q(value): return struct.pack('<Q',value)
def word(raw,offset): return struct.unpack_from('<Q',raw,offset)[0]
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def records(path):
    with Path(path).open('rb') as stream:
        while head:=stream.read(8):
            assert len(head)==8
            n=word(head,0); raw=stream.read(n); assert len(raw)==n
            yield raw

def needed(source):
    mode=word(source,8)
    if mode==1: return 464
    if mode==2: return 332+137*word(source,16)
    if mode==0 and word(source,16)>=12 and source[160:168]==b'HCPJNL01':
        count=struct.unpack_from('>I',source,168)[0]
        if count<=4096 and word(source,16)==12+137*count: return 320+144*count
    return 320

def normalize(source,output,returned):
    assert len(output)==returned and returned>=320
    assert word(output,0)==1 and word(output,16)==word(source,8)
    assert word(output,24)==len(source) and output[160:320]==source[:160]
    mode=word(source,8); status=word(output,8); count=word(output,32)
    assert status<=15 and word(output,80)<=1 and word(output,120)<=1 and word(output,128)<=1
    assert word(output,80) or output[88:120]==bytes(32)
    result=q(status)+q(word(output,152))+q(count)+q(word(output,40))+output[48:80]
    result+=q(word(output,80))+output[88:120]+output[120:144]
    assert len(result)==128
    returned_entry=b''; wire=b''; entries=b''
    if status:
        assert returned==320 and output[32:136]==bytes(104) and word(output,136)==MAX
        if mode==1:
            if status==3:
                index=word(output,144); assert index<word(source,16)
                assert source[160+144*index+16:160+144*index+48]==source[40:72]
            else: assert word(output,144)==MAX
        elif status in (2,5,6): assert word(output,144)==MAX
        else:
            assert mode==0 and word(output,144)<struct.unpack_from('>I',source,168)[0]
    else:
        assert word(output,144)==MAX and word(output,152)==0
        if mode==0:
            assert returned==320+144*count
            entries=output[320:]
        elif mode==1:
            assert returned==464
            returned_entry=output[320:]
            entries=source[160:]+(returned_entry if word(output,128) else b'')
            index=word(output,136); assert index<count
            assert entries[144*index:144*(index+1)]==returned_entry
        elif mode==2:
            assert returned==332+137*count
            entries=source[160:]; wire=output[320:]
        else:
            assert returned==320; entries=source[160:]
        assert len(entries)==144*count
        if mode!=1: assert word(output,128)==0 and word(output,136)==MAX
        if mode!=3: assert word(output,120)==0
    return result+entries+q(bool(returned_entry))+returned_entry+q(len(wire))+wire

class Probe:
    def __init__(self,path,symbol,work,evidence):
        self.library=ctypes.CDLL(str(path)); self.function=getattr(self.library,symbol)
        self.function.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3
        self.function.restype=ctypes.c_uint64
        self.work=work; self.counts=Counter(); self.symbol=symbol; self.maximum=0
        self.evidence=evidence
        self.actual=(work/(symbol+"-actual-semantic.bin")).open("xb")
    def call(self,source,capacity,workspace_size,label,semantic=None,code=None,declared=None):
        buffers=[bytearray(GUARD+source+GUARD),
                 bytearray(GUARD+b'\xb7'*capacity+GUARD),
                 bytearray(GUARD+b'\xa3'*workspace_size+GUARD)]
        before=[bytes(value) for value in buffers]
        arrays=[(ctypes.c_ubyte*len(value)).from_buffer(value) for value in buffers]
        ptrs=[ctypes.cast(ctypes.byref(value,len(GUARD)),ctypes.c_void_p) for value in arrays]
        extents=declared if declared is not None else (len(source),capacity,workspace_size)
        result=self.function(ptrs[0],extents[0],ptrs[1],extents[1],ptrs[2],extents[2])
        self.counts['calls']+=1; self.counts[label.split('/')[0]]+=1
        self.maximum=max(self.maximum,len(source))
        self.evidence.record(dict(group=label.split('/')[0],label=label,symbol=self.symbol,
            ordinal=self.counts['calls'],return_value=result,expected_code=code,
            actual_extents=[len(source),capacity,workspace_size],declared_extents=list(extents)),
            dict(source_before=before[0],output_before=before[1],workspace_before=before[2],
                 source_after=bytes(buffers[0]),output_after=bytes(buffers[1]),
                 workspace_after=bytes(buffers[2]),expected_semantic=semantic or b''))
        try:
            assert buffers[0]==before[0], 'source changed'
            for i in (1,2):
                assert buffers[i][:len(GUARD)]==GUARD and buffers[i][-len(GUARD):]==GUARD, 'guard changed'
            if code is not None:
                assert result==code, ('status',result,code)
                assert buffers[1]==before[1] and buffers[2]==before[2], 'early rejection wrote buffers'
                self.evidence.checked()
                return
            assert result<=capacity and result>=320, ('native result',result,capacity)
            output=bytes(buffers[1][len(GUARD):len(GUARD)+result])
            assert buffers[1][len(GUARD)+result:]==before[1][len(GUARD)+result:], 'output tail changed'
            observed=normalize(source,output,result)
            assert observed==semantic, 'full original result differs'
            if label.startswith('original-exact/'):
                self.actual.write(q(len(observed))+observed)
            workspace=buffers[2][len(GUARD):-len(GUARD)]
            assert workspace[192:320]==b'\xa3'*128 and workspace[608:]==b'\xa3'*(workspace_size-608)
            mode=word(source,8); status=word(output,8)
            unhashed=(mode in (2,3) or (mode==1 and (status or not word(output,128))))
            if mode==0:
                unhashed|=status in (2,5,6)
                unhashed|=status in (7,8,10) and word(output,144)==0
                unhashed|=status==0 and word(output,32)==0
            if unhashed: assert buffers[2]==before[2], 'non-hashing operation changed workspace'
            self.evidence.checked()
        except BaseException as exc:
            failure=self.work/'failure'; failure.mkdir(exist_ok=True)
            for name,raw in [('source.bin',source),('output.bin',bytes(buffers[1])),
                             ('workspace.bin',bytes(buffers[2])),('expected.bin',semantic or b'')]:
                (failure/name).write_bytes(raw)
            row=dict(label=label,symbol=self.symbol,return_value=result,expected_code=code,
                     actual_extents=[len(source),capacity,workspace_size],declared_extents=list(extents),
                     error=repr(exc),counts=dict(self.counts))
            (failure/'receipt.json').write_text(json.dumps(row,indent=2)+'\n')
            raise

def boundary_cases(probe,sources):
    base=next(s for s in sources if word(s,8)==3 and word(s,16)==0)
    for length in range(160):
        probe.call(base[:length],337,631,f'truncated-request/{length}',code=INVALID)
    for offset,values in [(0,(0,2,MAX)),(8,(4,MAX)),(16,(4097,MAX)),(24,(1,MAX)),
                          (144,(1,MAX)),(152,(1,MAX))]:
        for value in values:
            raw=bytearray(base); struct.pack_into('<Q',raw,offset,value)
            probe.call(bytes(raw),337,631,f'invalid-metadata/{offset}/{value}',code=INVALID)
    for mode in range(4):
        source=next(s for s in sources if word(s,8)==mode and word(s,16)<100)
        bad=[]
        if mode!=1:
            for offset in (32,40,71,72,103):
                raw=bytearray(source); raw[offset]=1; bad.append((f'proposal-{offset}',bytes(raw)))
        else:
            for kind in (4,MAX):
                raw=bytearray(source); struct.pack_into('<Q',raw,32,kind); bad.append((f'kind-{kind}',bytes(raw)))
        if mode!=3:
            for offset in (104,111,112,143):
                raw=bytearray(source); raw[offset]=1; bad.append((f'query-{offset}',bytes(raw)))
        for name,raw in bad:
            probe.call(raw,needed(source)+17,631,f'unused-field/{mode}/{name}',code=INVALID)
        for cap in (0,1,319):
            probe.call(source,cap,631,f'short-output/{mode}/{cap}',code=SHORT)
        for work in (0,1,607):
            probe.call(source,needed(source),work,f'short-workspace/{mode}/{work}',code=SHORT)
    raw_source=next(s for s in sources if word(s,8)==2 and word(s,16)>0)
    for kind in (4,MAX):
        raw=bytearray(raw_source); struct.pack_into('<Q',raw,168,kind)
        probe.call(bytes(raw),needed(raw_source),631,f'invalid-raw-kind/{kind}',code=INVALID)
    for which in range(3):
        for value in (CAP+1,1<<63,MAX):
            extents=[len(base),337,631]; extents[which]=value
            probe.call(base,337,631,f'declared-extent/{which}/{value}',code=INVALID,declared=extents)
    probe.call(base+bytes(CAP+1-len(base)),337,631,'actual-extent/source',code=INVALID)
    probe.call(base,CAP+1,631,'actual-extent/output',code=INVALID)
    probe.call(base,337,CAP+1,'actual-extent/workspace',code=INVALID)

def main():
    spec_path=Path(sys.argv[1]); spec=json.loads(spec_path.read_bytes())
    work=Path(spec['work']); work.mkdir(mode=0o700)
    report=dict(schema='codex.hia.control-planner-journal-native-probe.v1',passed=False,
        expected_source='complete original Rust Journal, full planner, 50 real type files and admitted original sha2',
        original_execution_timeout_seconds=60,python_semantic_oracle=False,
        whole_owner_qualified=False,declared_extents_are_not_huge_object_execution=True)
    sources=list(records(spec['requests'])); semantics=list(records(spec['semantics']))
    labels=[json.loads(line)['label'] for line in Path(spec['cases']).read_text().splitlines()]
    assert len(sources)==len(semantics)==len(labels)==3478
    probes=[]; evidence=Evidence(work); started=time.monotonic()
    try:
        for item in spec['libraries']:
            assert sha(item['path'])==item['sha256']
            probe=Probe(item['path'],item['symbol'],work,evidence); probes.append(probe)
            for i,(source,semantic,label) in enumerate(zip(sources,semantics,labels,strict=True)):
                capacity=needed(source)
                probe.call(source,capacity,608,'original-exact/'+label,semantic=semantic)
                probe.call(source,capacity+17,631,'original-tails/'+label,semantic=semantic)
                probe.call(source,capacity-1,631,'all-case-short-output/'+label,code=SHORT)
                probe.call(source,capacity,607,'all-case-short-workspace/'+label,code=SHORT)
            boundary_cases(probe,sources)
        assert evidence.verified==sum(evidence.counts.values())==28304
        report['passed']=True
    except BaseException as exc:
        report.update(error=repr(exc),traceback=traceback.format_exc())
    finally:
        evidence.close()
        for probe in probes: probe.actual.close()
        report['actual_semantic_streams']=[dict(path=str(work/(p.symbol+'-actual-semantic.bin')),
            bytes=(work/(p.symbol+'-actual-semantic.bin')).stat().st_size,
            sha256=sha(work/(p.symbol+'-actual-semantic.bin'))) for p in probes]
        report['evidence']={name:dict(path=str(work/name),bytes=(work/name).stat().st_size,
            sha256=sha(work/name)) for name in ('native-buffers.zlib.bin','native-calls.jsonl')}
        report['verified_native_calls']=evidence.verified
        report['elapsed_seconds']=time.monotonic()-started
        report['exports']=[dict(symbol=p.symbol,counts=dict(p.counts),maximum_source_bytes=p.maximum) for p in probes]
        report['calls']=sum(p.counts['calls'] for p in probes)
        path=work/'receipt.json'; path.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
        print(json.dumps(dict(passed=report['passed'],calls=report['calls'],receipt=str(path),
                             elapsed_seconds=report['elapsed_seconds'],error=report.get('error'))),flush=True)
    return 0 if report['passed'] else 1

if __name__=='__main__': raise SystemExit(main())
