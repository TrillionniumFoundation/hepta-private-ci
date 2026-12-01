"""External wait4 observation only; the frozen runner owns its test child."""
import hashlib,json,os,pathlib,subprocess,sys,time
root=pathlib.Path(__file__).resolve().parent
observation=root/'control_observation_fixture_corrected_once_v2'
observation.mkdir(mode=0o700,exist_ok=False)
started=time.monotonic();cpu=time.process_time()
with (observation/'stdout.log').open('xb') as out,(observation/'stderr.log').open('xb') as err:
    process=subprocess.Popen([sys.executable,'-B',str(root/'source/run_controls.py'),str(root/'controls_fixture_corrected_once_v2')],stdin=subprocess.DEVNULL,stdout=out,stderr=err,cwd=root/'source',env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
    pid,status,usage=os.wait4(process.pid,0)
    process.returncode=os.waitstatus_to_exitcode(status)
    out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
result=dict(schema='hepta-offline-control-external-observation-v1',pid_matched=pid==process.pid,reaped=True,exit_code=process.returncode,waited_tree_cpu_seconds=usage.ru_utime+usage.ru_stime,observer_cpu_before_receipt=time.process_time()-cpu,wall_before_receipt=time.monotonic()-started,automatic_retry=False,scope='External wait4 of the frozen runner; its reaped test-child CPU is already included in waited tree usage. No cleanup authority is inferred from this observer.')
result['streams']={n:dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest()) for n in ('stdout.log','stderr.log') for b in [(observation/n).read_bytes()]}
with (observation/'RESULT.json').open('xb') as f:f.write((json.dumps(result,sort_keys=True,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
print(json.dumps(result,sort_keys=True),flush=True)
raise SystemExit(process.returncode)
