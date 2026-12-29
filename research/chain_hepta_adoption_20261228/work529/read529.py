"""Read-only adapter for the specific Range V2 report. Never changes the original pipeline result."""
import hashlib,json,sys
from pathlib import Path

def need(ok):
    if not ok:raise ValueError('range qualification inputs')

def range_passed(d):
    # Keep this separate from all_passed reports used by other stages.
    if d.get('schema')!='hepta.moment-ndu-range-v2-qualification.v1' or 'all_passed'in d:return False
    n=d.get('numerical')
    return (d.get('passed')is True and isinstance(n,dict)and n.get('passed')is True
        and d.get('old_profiles')==d.get('old_profiles_rejected')==8
        and n.get('base_cases')==256 and n.get('rust_rows')==832 and n.get('derivative_checks')==192
        and d.get('training_steps')==n.get('training_steps')==0)
def digest(d):return hashlib.sha256(d).hexdigest()

def verify(root):
    def body(p,identity):
        data=(root/p).read_bytes()
        need((len(data),digest(data))==(identity['bytes'],identity['sha256']))
        return data
    f=json.loads(body('FINAL_GATE_RECEIPT.json',dict(bytes=2243,sha256='34017639c760954edc23f61da9d2fc91752e4978ff46780d6d5a2736c183c9e7')))
    need(f['stage']=='range'and f['all_passed']is False and f['error_type']=='AssertionError')
    need([x['name']for x in f['stages']]==['just-test','just-fix','build-probe','scientific-qualification'])
    source=None;stages=[]
    for item in f['stages']:
        name=item['name']
        s=json.loads(body(name+'.receipt.json',item['receipt']))
        need(s['name']==name and s['exit_code']==item['child_exit_code']==item['wrapper_exit_code']==0)
        need(s['timed_out']is False and s['source_changed']is item['source_changed']is False)
        if source is None:source=s['sources_before']
        need(len(source)==85 and s['sources_after']==source==s['sources_before'])
        stages.append(name)
        for k in ('stdout','stderr'):
            log=body(name+'.'+k+'.log',s[k])
            if name=='scientific-qualification'and k=='stdout':
                reported=json.loads(log)
    data=(root/'qualification_v1/RANGE_QUALIFICATION.json').read_bytes()
    need(digest(data)=='743e09bbd5a05ca3fdf8eec608d8269eb12368c6c933a711fd53ec2b47880aa8')
    d=json.loads(data)
    need(reported==d and range_passed(d))
    controls=[{**d,'passed':False},{**d,'passed':1},{**d,'all_passed':True},
              {**d,'schema':'other'},{**d,'numerical':{**d['numerical'],'passed':False}},
              {**d,'old_profiles_rejected':7},{**d,'numerical':{**d['numerical'],'rust_rows':831}}]
    need(not any(map(range_passed,controls)))
    return dict(historical_outer_passed=f['all_passed'],historical_error=f['error_type'],
        source_identities=len(source),stages=stages,scientific_schema=d['schema'],
        range_scientific_passed=range_passed(d),unit_controls=len(controls),
        new_training_steps=0,new_rust_jobs=0,changed_original_files=0)
if __name__=='__main__':print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
