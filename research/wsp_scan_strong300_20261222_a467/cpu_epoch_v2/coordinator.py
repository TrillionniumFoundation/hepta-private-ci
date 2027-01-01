"""Run each independently frozen CPU trajectory once, with at most two children."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib,json,os,resource,shutil,subprocess,sys,time,traceback
HERE=Path(__file__).resolve().parent
CPU_PATH='/home/qian-qi/wsp_scan_strong_cpu_r2_20261222_a467/wheel_cp314_v2/pkg:/home/qian-qi/wsp_scan_strong_cpu_r2_20261222_a467/retained_cp314_v1/pkg'
def save(path,value):
 data=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
 with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
def run(item):
 folder=HERE/'runs'/item['id'];folder.mkdir(exist_ok=False)
 source=HERE/item['driver'];raw=source.read_bytes()
 assert hashlib.sha256(raw).hexdigest()==item['sha256'] and len(raw)==item['bytes']
 start=time.monotonic();save(folder/'START.json',{'driver':item,'started_unix':time.time(),'model_runs_previously_started':0})
 with (folder/'stdout.txt').open('xb') as out,(folder/'stderr.txt').open('xb') as err:
  process=subprocess.Popen([sys.executable,'-B',str(source)],cwd=folder,env=dict(os.environ,PYTHONPATH=CPU_PATH,PYTHONDONTWRITEBYTECODE='1'),stdout=out,stderr=err)
  try:code=process.wait(timeout=1230)
  except subprocess.TimeoutExpired:
   process.kill();code=process.wait()
 status=json.loads((folder/'result.json').read_bytes()) if (folder/'result.json').exists() else {}
 row={'id':item['id'],'exit_code':code,'status':status.get('status','no_terminal_result'),'phase':status.get('phase'),'optimizer_updates':status.get('counts',{}).get('optimizer_completed',0),'CPU_seconds':status.get('cpu_seconds'),'wall_seconds':time.monotonic()-start,'result_sha256':hashlib.sha256((folder/'result.json').read_bytes()).hexdigest() if (folder/'result.json').exists() else None}
 save(folder/'OWNER_RESULT.json',row);print(json.dumps(row),flush=True);return row

def main(expected):
 raw=(HERE/'PROTOCOL.json').read_bytes();assert hashlib.sha256(raw).hexdigest()==expected
 p=json.loads(raw);assert len(p['trajectories'])==10 and p['parallelism']==2
 assert shutil.disk_usage(HERE).free>=3*1024**3
 (HERE/'runs').mkdir(exist_ok=False)
 start,cpu=time.monotonic(),time.process_time();result={'completed':False,'protocol_sha256':expected,'children':[],'no_automatic_replay':True}
 try:
  with ThreadPoolExecutor(max_workers=2) as pool:
   futures=[pool.submit(run,item) for item in p['trajectories']]
   for future in as_completed(futures):result['children'].append(future.result())
  result['completed']=len(result['children'])==10 and all(x['exit_code']==0 and x['status']=='completed' and x['optimizer_updates']==300 for x in result['children'])
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 finally:
  usage=resource.getrusage(resource.RUSAGE_CHILDREN)
  result.update(wall_seconds=time.monotonic()-start,coordinator_CPU_seconds=time.process_time()-cpu,aggregate_child_CPU_seconds=usage.ru_utime+usage.ru_stime,optimizer_updates=sum(x['optimizer_updates'] for x in result['children']))
  save(HERE/'EPOCH_RESULT.json',result);print(json.dumps(result),flush=True)
 assert result['completed'],'retain incomplete epoch; no implicit retry'
if __name__=='__main__':main(sys.argv[1])
