"""Run only on a configured HeptaRuntime compute controller. Never resubmit an unknown job."""
import sys,json,subprocess as sp,hashlib,pathlib,tempfile,time
p=sys.argv[1];k='cells10-window-'+p+'-92276e'
def step(cmd,*extra):
    r=sp.run(['hepta-compute',cmd,'--request-id',k,*extra],capture_output=True,text=True,timeout=700)
    obj=json.loads(r.stdout);q=obj.get('result',obj.get('error',{}).get('details',{}).get('job',{}))
    visible={a:q.get(a)for a in ['request_id','state','provider','provider_request_id','last_error','updated_at','error_code','outcome'] if a in q}
    visible.update(command=cmd,ok=obj.get('ok'),code=obj.get('error',{}).get('code'))
    if 'release' in q.get('effects',{}):visible['released']=q['effects']['release'].get('status')
    print(json.dumps(visible,ensure_ascii=True),flush=True)
    if q.get('state')=='COLLECTED' and q.get('outcome',{}).get('compute_succeeded'):
        b=(pathlib.Path(q['outputs']['directory'])/'artifacts'/'result.json').read_bytes()
        print('HASH',hashlib.sha256(b).hexdigest(),len(b),flush=True)
        print('ARTIFACT',b.decode(),flush=True)
    return q.get('state','error')
if sys.argv[2]=='start':
    with tempfile.TemporaryDirectory(prefix='cell10-w-')as folder:
        f=pathlib.Path(folder)/'win10.py';f.write_text(sys.stdin.read())
        print('SOURCE',hashlib.sha256(f.read_bytes()).hexdigest(),flush=True)
        state=step('plan','--provider',p,'--accelerator','cpu','--timeout','300','--source',str(f),'--artifact','result.json')
        if state!='PLANNED':sys.exit(0)
        state=step('execute')
else:state=step('inspect')
for _ in range(22):
    if state in ('REMOTE_TERMINAL','RELEASE_PENDING'):state=step('collect')
    if state in ('COLLECTED','REJECTED','CLEANED_NOT_EXECUTED','RECONCILIATION_REQUIRED','error'):break
    time.sleep(12);state=step('inspect')
