"""Read public release file sizes and identities at the already observed revision."""
import hashlib,json,os,resource,signal,time,urllib.request
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(5,5))
resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,)*2)
resource.setrlimit(resource.RLIMIT_FSIZE,(1024*1024,)*2)
resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
os.nice(15);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});signal.alarm(22)
root=Path('/tmp/wsp0b80-alter-release-tree-v1');root.mkdir(mode=0o700)
rev='34349f603323864809f3b44d037432250d21ef9c'
start,cpu=time.monotonic(),time.process_time();records=[]
for stem,sub in [('table2_3','records/table2_3'),('plans','plans')]:
    url='https://huggingface.co/api/datasets/lzrbit/ALTER/tree/'+rev+'/'+sub+'?recursive=false&expand=false'
    with urllib.request.urlopen(url,timeout=8) as response:
        raw=response.read(131073)
    if len(raw)>131072:raise ValueError('RESPONSE_CAP')
    data=json.loads(raw)
    if not isinstance(data,list):raise ValueError('TREE_TYPE')
    with (root/(stem+'.json')).open('xb') as out:
        out.write(raw);out.flush();os.fsync(out.fileno())
    records.append(dict(stem=stem,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
                        entries=len(data),data=data))
result=dict(revision=rev,records=records,cpu_seconds=time.process_time()-cpu,
            wall_seconds=time.monotonic()-start,science_executions=0)
with (root/'RESULT.json').open('x') as out:
    json.dump(result,out);out.write('\n');out.flush();os.fsync(out.fileno())
print(json.dumps(result,sort_keys=True))
