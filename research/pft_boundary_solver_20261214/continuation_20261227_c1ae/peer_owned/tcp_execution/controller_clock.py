import hashlib,json,os,pathlib,platform,sys,time
root=pathlib.Path(__file__).resolve().parent;ledger=root/'CONTROLLER_EVENTS.private.jsonl';name=sys.argv[1]
if ledger.exists():
 old=[json.loads(line) for line in ledger.read_text().splitlines()]
 found=[r for r in old if r['event']==name]
 if found:print(json.dumps(found[0],sort_keys=True));raise SystemExit(0)
r={'event':name,'monotonic_ns':str(time.monotonic_ns()),'utc_ns':str(time.time_ns()),'controller_host_sha256':hashlib.sha256(platform.node().encode()).hexdigest(),'controller_boot_sha256':hashlib.sha256(pathlib.Path('/proc/sys/kernel/random/boot_id').read_bytes()).hexdigest(),'clock_scope':'One ROG external-controller monotonic clock across dispatch and polling; no AI395 monotonic clock is merged.'}
os.umask(0o077)
with ledger.open('a') as f:f.write(json.dumps(r,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
print(json.dumps(r,sort_keys=True))
