"""Dedicated actual-slice Candidate ABI; the original 1 MiB probe is unchanged."""
import ctypes,hashlib,struct,time
from pathlib import Path
from test_prompt_portfolio_selection_abi import Guard
from control_digest_stream_evidence import Evidence
from control_candidate_digest_protocol import native_frame
from control_candidate_digest_cases import canonical_message_size,workspace_size
ISIZE_MAX=(1<<63)-1
PROFILE='candidate-owned-slice-extents-v1'
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
class CandidateSliceProbe:
 """A separate profile for this fixed kernel; the original CAP probe is unchanged."""
 def __init__(self,row,evidence):
  path=Path(row['path'])
  assert path.stat().st_size==row['bytes'] and sha(path)==row['sha256']
  assert row['symbol'] in ('f0','codex_hia_control_candidate_digest')
  self.library=ctypes.CDLL(str(path))
  self.function=getattr(self.library,row['symbol'])
  self.function.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3
  self.function.restype=ctypes.c_uint64
  self.symbol=row['symbol'];self.evidence=evidence
 def invoke(self,source,output,work,label,group='complete-original-candidate',write_output=None,write_work=None):
  assert ctypes.sizeof(ctypes.c_void_p)==8
  assert all(type(value) is bytes and len(value)<=ISIZE_MAX for value in (source,output,work))
  assert write_output is None or 0<=write_output<=len(output)
  assert write_work is None or 0<=write_work<=len(work)
  si,so,sw=Guard(source),Guard(output),Guard(work)
  started=time.monotonic()
  returned=self.function(si.pointer,len(source),so.pointer,len(output),sw.pointer,len(work))
  elapsed=time.monotonic()-started
  self.evidence.record(dict(symbol=self.symbol,label=label,group=group,
   memory_profile=PROFILE,returned=returned,elapsed_seconds=elapsed,
   source_bytes=len(source),output_capacity=len(output),workspace_capacity=len(work)),{
    'source_before':bytes([0xA5])*33+source+bytes([0xA5])*49,
    'source_after':si.complete(),
    'output_before':bytes([0xA5])*33+output+bytes([0xA5])*49,
    'output_after':so.complete(),
    'work_before':bytes([0xA5])*33+work+bytes([0xA5])*49,
    'work_after':sw.complete()})
  si.guards();so.guards();sw.guards()
  after_output,after_work=so.body(),sw.body()
  assert si.body()==source
  if write_output is not None:assert after_output[write_output:]==output[write_output:]
  if write_work is not None:assert after_work[write_work:]==work[write_work:]
  return returned,after_output,after_work

 def reject_declared_extent(self,source,output,work,buffer_index,declared_extent,label):
  """Exercise invalid ABI lengths using only the supplied small, real buffers."""
  assert ctypes.sizeof(ctypes.c_void_p)==8
  assert type(buffer_index) is int and buffer_index in (0,1,2)
  assert type(declared_extent) is int and declared_extent in (1<<63,(1<<64)-1)
  actual=(source,output,work)
  assert all(type(value) is bytes and 0<len(value)<=4096 for value in actual)
  lengths=[len(value) for value in actual]
  lengths[buffer_index]=declared_extent
  si,so,sw=Guard(source),Guard(output),Guard(work)
  started=time.monotonic()
  returned=self.function(si.pointer,lengths[0],so.pointer,lengths[1],sw.pointer,lengths[2])
  elapsed=time.monotonic()-started
  self.evidence.record(dict(symbol=self.symbol,label=label,group='declared-extent-rejection',
   memory_profile=PROFILE,returned=returned,elapsed_seconds=elapsed,
   source_bytes=len(source),output_capacity=len(output),workspace_capacity=len(work),
   declared_source_bytes=lengths[0],declared_output_capacity=lengths[1],
   declared_workspace_capacity=lengths[2],oversized_buffer=('source','output','workspace')[buffer_index],
   declared_length_only=True,actual_oversized_object_executed=False),{
    'source_before':bytes([0xA5])*33+source+bytes([0xA5])*49,
    'source_after':si.complete(),
    'output_before':bytes([0xA5])*33+output+bytes([0xA5])*49,
    'output_after':so.complete(),
    'work_before':bytes([0xA5])*33+work+bytes([0xA5])*49,
    'work_after':sw.complete()})
  si.guards();so.guards();sw.guards()
  assert returned==(1<<32)-1
  assert si.body()==source and so.body()==output and sw.body()==work
  self.evidence.checked()
  return dict(symbol=self.symbol,buffer=('source','output','workspace')[buffer_index],
   declared_extent=declared_extent,returned=returned,
   actual_source_bytes=len(source),actual_output_bytes=len(output),actual_workspace_bytes=len(work),
   guarded_buffers_unchanged=True,actual_oversized_object_executed=False)

Probe=CandidateSliceProbe
def flow_original(probe,case,digest,label,fill=0x5A,group='original-candidate'):
    source=native_frame(case)
    needed=workspace_size(case);count=len(case.candidates);canonical_bytes=canonical_message_size(case)
    initial_work=bytes([fill])*(needed+17)
    got,output,work=probe.invoke(source,bytes([0x6D])*81,initial_work,label,group,write_output=64,write_work=needed)
    assert got==64 and output[:64]==struct.pack('<4Q',1,count,canonical_bytes,needed)+digest
    assert struct.unpack_from('<5Q',work)==(1,2,canonical_bytes,0,3)
    assert work[40:64]==bytes(24) and work[128:320]==initial_work[128:320]
    assert struct.unpack_from('<4Q',work,608)==(count,canonical_bytes,needed,3)
    assert b''.join(struct.unpack_from('<Q',work,320+8*i)[0].to_bytes(8,'big') for i in range(4))==digest
    probe.evidence.checked()
    return work
