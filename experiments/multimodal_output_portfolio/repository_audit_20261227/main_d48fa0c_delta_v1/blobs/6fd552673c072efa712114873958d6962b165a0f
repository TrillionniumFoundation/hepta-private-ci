"""Launch one fixed evaluator mode and retain whole-process CPU and exit status."""
import time
_WALL_START=time.monotonic()
import argparse,hashlib,json,os,resource,subprocess,sys
from pathlib import Path

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=('prepare','run','mechanics'),required=True)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--receipt-directory',type=Path,required=True)
    a=p.parse_args();input_raw=a.input.read_bytes();item=json.loads(input_raw)
    request=item['request'] if a.mode=='run' else item
    assert pin(Path(__file__).read_bytes())==request['execution_driver']['identity']
    source=Path(request['evaluator_path'])
    assert pin(source.read_bytes())==request['evaluator_identity']
    if a.mode=='mechanics':
        source=Path(request['mechanics_source']['path'])
        assert pin(source.read_bytes())==request['mechanics_source']['identity']
        command=[sys.executable,str(source),'--request',str(a.input),'--fixtures',request['mechanics_fixtures']['path'],'--output',str(a.output)]
    else:command=[sys.executable,str(source),'--prepare' if a.mode=='prepare' else '--freeze',str(a.input),'--output',str(a.output)]
    a.receipt_directory.mkdir(parents=True,exist_ok=False,mode=0o700)
    with (a.receipt_directory/'CHILD.stdout.txt').open('xb') as out,(a.receipt_directory/'CHILD.stderr.txt').open('xb') as err:
        child=subprocess.run(command,stdout=out,stderr=err)
        out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    self_cpu=time.process_time();child_cpu=usage.ru_utime+usage.ru_stime
    result={'schema':'hepta.wsp.nine-readout-process-cost.v1','mode':a.mode,'exit_code':child.returncode,
        'input':pin(input_raw),'driver':pin(Path(__file__).read_bytes()),'executed_source':pin(source.read_bytes()),
        'wrapper_total_CPU_seconds_including_imports':self_cpu,'waited_children_CPU_seconds_including_imports':child_cpu,
        'whole_process_CPU_seconds_with_waited_children':self_cpu+child_cpu,
        'wall_seconds_after_initial_time_import':time.monotonic()-_WALL_START,
        'child_max_rss_platform_units':usage.ru_maxrss,
        'stdout':pin((a.receipt_directory/'CHILD.stdout.txt').read_bytes()),
        'stderr':pin((a.receipt_directory/'CHILD.stderr.txt').read_bytes()),
        'inner_evaluator_timings_are_nested_not_additional_costs':True}
    raw=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
    with (a.receipt_directory/'PROCESS_COST.public.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps(result,sort_keys=True),flush=True)
    sys.exit(child.returncode)

if __name__=='__main__':main()
