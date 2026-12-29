import os, json, time, resource, signal
from pathlib import Path
signal.signal(signal.SIGALRM, lambda *unused: os._exit(124))
signal.alarm(20)
resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
root = Path('/data/HeptaRuntimeTasks/ndu-shared-W-iterative-J-29c21622-data-v1')
raw = Path('/proc/meminfo').read_bytes()
mem = {line.split(':')[0]: int(line.split()[1]) * 1024 for line in raw.decode().splitlines() if line.split()[-1] == 'kB'}
f = os.statvfs(root)
value = {'schema':'root.iterative-J.immediate-resource-observation.v1','unix_ns':time.time_ns(),'free_bytes':f.f_bavail*f.f_frsize,'required_free_bytes':64 << 30,'memory_available_bytes':mem['MemAvailable'],'required_available_memory_bytes':20 << 30,'allowed_cpus':sorted(os.sched_getaffinity(0)),'meminfo_original':raw.decode(),'producer_output_exists':(root/'first_iterative_v1').exists(),'observation_is_not_reservation':True,'model_or_scientific_calls':0}
value['passed'] = value['free_bytes'] >= value['required_free_bytes'] and value['memory_available_bytes'] >= value['required_available_memory_bytes'] and 23 in value['allowed_cpus'] and not value['producer_output_exists']
body = (json.dumps(value,sort_keys=True,separators=(',',':'))+chr(10)).encode()
p = root/'CURRENT_RESOURCES.actual.json'
fd = os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
try:
    with os.fdopen(fd,'wb',closefd=False) as stream:
        stream.write(body);stream.flush();os.fsync(fd)
finally:os.close(fd)
fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
try:os.fsync(fd)
finally:os.close(fd)
if p.read_bytes()!=body:raise RuntimeError('Full resource observation readback')
print(body.decode(),end='',flush=True)
os._exit(0 if value['passed'] else 1)
