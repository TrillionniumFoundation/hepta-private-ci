"""Single real lock-contention and mixed-role handover, without retries."""
import runpy,json,time
from pathlib import Path
api=runpy.run_path(str(Path(__file__).with_name('av_product_check.py')))

def attempt():
    invoke,check,job,now,rejected=[api[k] for k in ('invoke','check','job','MONO','rejected')]
    with api['private']() as path:
        old=job(3,'cell',6)
        row={'installed':api['install'](path,old)}
        try:
            p,row['marker']=invoke(path,old,'stop_observed',wait=True)
        except RuntimeError as e:
            row['miss']=json.loads(str(e))
            row['audit']=invoke(path,old,'inspect')
            return row
        try:
            row['contending_install']=rejected(invoke(path,job(4,'neuron',1),'install',api['OPT']),'WriterUnavailable')
        finally:
            p.kill();p.communicate(timeout=3);check(p.returncode==-9,p.returncode)
        time.sleep(max(0,(old['at']+2_030_000-now())/1_000_000))
        row['old_age_us']=now()-old['at']
        new=job(4,'neuron',1)
        row['switch']=api['install'](path,new)
        check(not row['switch']['admitted'],row)
        row['new_held']=rejected(invoke(path,new),'previous_request_held')
        row['retired_old']=rejected(invoke(path,old),'inactive')
        row['drain']=invoke(path,old,'drain')
        check(row['drain']['drained'] and not row['drain']['calls'] and row['drain']['proposal'] is None and row['drain']['charge']==63,row)
        row['result']=out=invoke(path,new)
        row['new_audit']=a=invoke(path,new,'inspect')
        if out['ok']:api['valid'](out,new,a)
        row['old_audit']=oa=invoke(path,old,'inspect')
        check(not oa['active'] and oa['state']=='Completed' and oa['usage']==63 and oa['typed'],oa)
        return row

if __name__=='__main__':
    print(json.dumps(attempt(),sort_keys=True,indent=2))
