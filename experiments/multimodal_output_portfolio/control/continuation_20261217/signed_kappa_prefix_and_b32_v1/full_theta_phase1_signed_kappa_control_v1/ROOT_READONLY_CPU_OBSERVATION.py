import json,os,pathlib,time
def snapshot():
 result={}
 for line in pathlib.Path('/proc/stat').read_text().splitlines():
  fields=line.split()
  if fields and fields[0].startswith('cpu') and fields[0][3:].isdigit():
   values=list(map(int,fields[1:9]))
   result[int(fields[0][3:])]=values
 return result
allowed=sorted(os.sched_getaffinity(0))
first=snapshot();start=time.monotonic();time.sleep(1);second=snapshot();elapsed=time.monotonic()-start
rows=[]
for core in allowed:
 if core in first and core in second:
  delta=[b-a for a,b in zip(first[core],second[core])];total=sum(delta)
  rows.append({'cpu':core,'ticks':delta,'total':total,'idle_plus_iowait':delta[3]+delta[4],'busy_fraction':None if not total else (total-delta[3]-delta[4])/total})
memory={}
for line in pathlib.Path('/proc/meminfo').read_text().splitlines():
 key,value=line.split(':',1)
 if key in ('MemTotal','MemAvailable','SwapTotal','SwapFree'):memory[key]=value.strip()
print(json.dumps({'schema':'read-only-current-desktop-cpu-placement-observation.v1','allowed_affinity':allowed,'elapsed_seconds':elapsed,'clock_ticks_per_second':os.sysconf('SC_CLK_TCK'),'cpu_samples':rows,'loadavg':pathlib.Path('/proc/loadavg').read_text().strip(),'cpu_pressure':pathlib.Path('/proc/pressure/cpu').read_text().strip(),'memory':memory,'historical_cause_identified':False,'reservation_created':False,'existing_processes_modified':False}),flush=True)
