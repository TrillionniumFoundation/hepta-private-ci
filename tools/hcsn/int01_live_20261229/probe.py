"""Select only the on-demand integration test and collect its result."""
def run_selected(binary,work,listing):
    names=sorted(re.findall(r'^(.+): test$',listing,re.M))
    ensure(len(names)==len(set(names))==334 and names.count(CASE)==1,'live test scope')
    plan=json.loads(PLAN)
    needed={'0.1B':3,'0.5B':6,'1B':10}[plan['size']]<<30
    available=next(int(r.split()[1])*1024 for r in Path('/proc/meminfo').read_text().splitlines()
                   if r.startswith('MemAvailable:'))
    limit=Path('/sys/fs/cgroup/memory.max')
    if limit.is_file() and limit.read_text().strip()!='max':
        available=min(available,int(limit.read_text())-int(limit.with_name('memory.current').read_text()))
    ensure(available>=needed,'insufficient memory for live physical test')
    ensure(sha(PEER)==plan['worker'],'worker bytes')
    print('LIVE',len(names),plan['size'],CASE,flush=True)
    for filename,content in [('peer.py',PEER),('plan.json',PLAN)]:
        path=work/filename
        with path.open('xb') as destination:
            destination.write(content)
        path.chmod(0o400)
    out,rec=monitor(binary,work,work/'live.log',CASE)
    actual=re.findall(r'^test (.*?) \.\.\. (ok|ignored|FAILED)\b',out,re.M)
    if (rec['returncode'] or rec['stop'] or rec['started']!=1 or rec['nested_count']
        or not rec['tmpfs'] or not rec['temporary_cases_removed'] or actual!=[(CASE,'ok')]
        or not re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 333 filtered out',out)):
        tail=out[-3300:].replace(str(work),'<trial>').replace(str(Path.home()),'<home>')
        raise RuntimeError((rec,tail))
    result=json.loads((work/'live-output.json').read_bytes())
    ensure(result['starts']==1 and result['plan']==sha(PLAN) and result['worker']==sha(PEER)
           and result['finish']['calls']==result['finish']['commits']==4,'frame accounting')
    return out,dict(exact=rec,exact_name=CASE,listed=len(names),all_listed=index_id(names),
                    build_medium=media(work)[1],temporary_home=True,persistence_qualification=False,
                    observed=result,test_args=['--test-threads=1','--color','never','--format','pretty','--exact',CASE])
