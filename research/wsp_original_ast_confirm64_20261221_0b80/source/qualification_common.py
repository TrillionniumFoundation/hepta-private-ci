"""Pinned, bounded support for one baseline qualification; no policy math."""
from pathlib import Path
import os,resource,signal,time
from event_io import need,read,pin,json_read

def contract(root,protocol_sha):
 root=Path(root).resolve();raw=read(root/'PROTOCOL.json');need(pin(raw)['sha256']==protocol_sha,'reviewed protocol SHA')
 p=json_read(root/'PROTOCOL.json');need(p['schema']=='hepta.originalast64.protocol.v2' and p['root']==str(root),'fixed event root/schema')
 need(p['original_states']==28811 and p['original_worlds']==64 and p['full_Actor_calls']==57622,'fixed64 input count')
 for name,identity in p['sources'].items():read(root/name,identity)
 m=json_read(root/'INPUT_MANIFEST.json',p['input_manifest'])
 need(m['schema']=='hepta.originalast64.allowed-input.v1' and len(m['cases'])==64,'allowed manifest')
 need(sum(c['states'] for c in m['cases'])==28811 and len({c['output_name'] for c in m['cases']})==64,'complete fixed64')
 return root,p,m

def budget(name,p):
 limits=p['stage_caps'][name]
 need(limits==dict(CPU_soft_seconds=240,CPU_hard_seconds=250,wall_seconds=430,output_bytes=100663296,file_bytes=8388608),'fixed stage allocation')
 need(resource.getrlimit(resource.RLIMIT_CPU)==(240,250),'inherited bounded child CPU')
 resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
 resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608));resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
 affinity=sorted(os.sched_getaffinity(0));need(bool(affinity),'existing affinity');os.sched_setaffinity(0,{affinity[0]})
 need(os.nice(0)>=15,'nice15 or greater')
 def alarm(signum,frame):raise TimeoutError('frozen stage wall cap')
 signal.signal(signal.SIGALRM,alarm);signal.alarm(430)
 def cpu_alarm(signum,frame):raise TimeoutError('frozen stage soft CPU cap')
 signal.signal(signal.SIGXCPU,cpu_alarm)
 signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGXCPU})
 wall=time.monotonic()
 def check():
  need(time.process_time()<230 and time.monotonic()-wall<420,'reserve for final metadata within CPU/wall cap')
 return wall,check

def first_legal(q,mask):
 need(len(q)==len(mask)==6 and all(type(x) is bool for x in mask),'six legal-mask axes')
 legal=[i for i,yes in enumerate(mask) if yes];need(bool(legal),'nonempty legal mask');best=legal[0]
 for a in legal[1:]:
  if q[a]>q[best]:best=a
 return best

def stage_resources(start):
 return dict(CPU_seconds_including_interpreter_start=time.process_time(),wall_seconds=time.monotonic()-start,
  max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,affinity=sorted(os.sched_getaffinity(0)),nice=os.nice(0))

def manifest_identity(out):
 return pin(read(out.root/'OUTPUT_MANIFEST.json'))
