"""One real-time late-terminal probe, preserving every missed barrier."""
import runpy,json,time
from pathlib import Path

api=runpy.run_path(str(Path(__file__).with_name('av_product_check.py')))
def attempt():
    invoke,check,job,now,rejected=[api[k] for k in ('invoke','check','job','MONO','rejected')]
    with api['private']() as path:
        j=job(1,'cell',5)
        install=api['install'](path,j)
        row={'install':install}
        try:
            row['marker']=api['stop'](path,j,'stop_observed')
        except RuntimeError as e:
            row['miss']=json.loads(str(e))
            check(not row['miss']['ok'],row)
            row['reopened']=invoke(path,j,'inspect')
            return row
        time.sleep(max(0,(j['at']+2_080_000-now())/1_000_000))
        row['late_age_us']=now()-j['at']
        row['expired']=rejected(invoke(path,j),'expired')
        row['retire']=invoke(path,j,'revoke')
        row['settle']=invoke(path,j,'drain')
        row['reopened']=invoke(path,j,'inspect')
        check(row['retire']['state']=='Cancelling' and row['settle']['drained'] and row['settle']['proposal'] is None and
              row['settle']['calls']==0 and row['reopened']['state']=='Completed' and row['reopened']['usage']==63 and
              row['reopened']['typed'] and not row['reopened']['active'],row)
        new=job(2,'cell',5)
        row['new_install']=api['install'](path,new)
        row['new_result']=out=invoke(path,new)
        row['new_audit']=a=invoke(path,new,'inspect')
        if out['ok']:api['valid'](out,new,a)
        return row

if __name__=='__main__':
    print(json.dumps(attempt(),sort_keys=True,indent=2))
