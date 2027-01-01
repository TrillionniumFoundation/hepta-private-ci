"""Fixed disjoint process allocations; no model or optimization code."""
import os,resource,signal,time
from event_io import need
MIB=1048576
TOTAL_CAPS=dict(CPU_seconds=900,wall_seconds=1200,memory_bytes=2147483648,output_bytes=512*MIB)
PHASE_CAPS={
 'fit':dict(CPU_soft_seconds=240,CPU_hard_seconds=250,wall_seconds=300,output_bytes=64*MIB),
 'applied':dict(CPU_soft_seconds=290,CPU_hard_seconds=300,wall_seconds=420,output_bytes=128*MIB),
 'evaluation':dict(CPU_soft_seconds=290,CPU_hard_seconds=300,wall_seconds=450,output_bytes=248*MIB)}
FILE_BYTES=8*MIB
CONTROLLER_BYTES=16*MIB
LOG_BYTES=6*FILE_BYTES
ALLOCATED_OUTPUT_BYTES=sum(x['output_bytes'] for x in PHASE_CAPS.values())+CONTROLLER_BYTES+LOG_BYTES
NOMINAL_CPU_HARD_SUM=32+sum(x['CPU_hard_seconds'] for x in PHASE_CAPS.values())
need(ALLOCATED_OUTPUT_BYTES==504*MIB and NOMINAL_CPU_HARD_SUM==882,'fixed aggregate partitions')

def enforce_phase(phase):
 caps=PHASE_CAPS[phase]
 need(resource.getrlimit(resource.RLIMIT_CPU)==(caps['CPU_soft_seconds'],caps['CPU_hard_seconds']),'inherited child CPU allocation')
 need(resource.getrlimit(resource.RLIMIT_FSIZE)==(FILE_BYTES,FILE_BYTES),'inherited file cap')
 need(resource.getrlimit(resource.RLIMIT_AS)==(TOTAL_CAPS['memory_bytes'],)*2,'inherited address space cap')
 need(os.nice(0)>=15 and len(os.sched_getaffinity(0))==1,'single CPU nice15')
 def alarm(signum,frame):raise TimeoutError('fixed phase soft CPU/wall budget')
 signal.signal(signal.SIGALRM,alarm);signal.alarm(caps['wall_seconds'])
 signal.signal(signal.SIGXCPU,alarm);signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGXCPU})
 return dict(phase=phase,caps=caps,CPU_at_phase_entry=time.process_time(),
  watchdog_scope='active through phase writes and stdout; controller requires durable exit')
