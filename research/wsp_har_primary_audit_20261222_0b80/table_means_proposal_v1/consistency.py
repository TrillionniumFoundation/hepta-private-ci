"""Exact rounding-interval checks of 60 published decimal means; no author imports."""
import hashlib,json,os,re,resource,signal,sys,time
from fractions import Fraction as F
from pathlib import Path

def need(x,msg):
    if not x: raise AssertionError(msg)

def raw_read(path,cap):
    with open(path,'rb') as f: raw=f.read(cap+1)
    need(len(raw)<=cap,'input byte cap')
    return raw

def interval(word):
    need(type(word) is str and len(word)<=16 and re.fullmatch(r'[0-9]+\.[0-9]+',word),'decimal lexical form')
    value=F(word); half=F(1,2*10**len(word.split('.')[1]))
    return value-half,value+half

def overlap(a,b): return max(a[0],b[0])<=min(a[1],b[1])
def words(pair): return [str(x) for x in pair]

def write_json(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()
    need(len(raw)<=65536,'output per-file cap')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f: f.write(raw);f.flush();os.fsync(f.fileno())
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(2,3))
    resource.setrlimit(resource.RLIMIT_AS,(128*1024*1024,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(65536,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    signal.signal(signal.SIGALRM,lambda *_: (_ for _ in ()).throw(TimeoutError('wall5')))
    signal.alarm(5); t=time.monotonic(); c=time.process_time()
    need(len(sys.argv)==3,'protocol path and expected sha')
    here=Path(__file__).resolve().parent; p_raw=raw_read(sys.argv[1],32768)
    need(hashlib.sha256(p_raw).hexdigest()==sys.argv[2],'protocol sha')
    p=json.loads(p_raw);need(p['status']=='FROZEN_APPROVED_ONCE','frozen status')
    for name,pin in p['inputs'].items():
        raw=raw_read(here/name,65536)
        need(len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256'],'input '+name)
    d=json.loads(raw_read(here/'PUBLISHED_MEANS.json',65536))
    need(list(d['rows'])==['Haiku','Sonnet','Opus'] and set(d['overall'])==set(d['rows']),'model axis')
    need(d['fields']==['wall_minutes','input_M','output_M','total_M'] and len(d['datasets'])==4,'metric/dataset axis')
    out=here/'result_once';out.mkdir(mode=0o700)
    write_json(out/'START.json',{'event':p['event'],'protocol_sha256':sys.argv[2],'input_pins':p['inputs'],'no_model_or_author_module_execution':True})
    means=[];totals=[]
    for model,rows in d['rows'].items():
        need(len(rows)==4 and all(len(row)==4 for row in rows) and len(d['overall'][model])==4,'table shape')
        for j,field in enumerate(d['fields']):
            ints=[interval(row[j]) for row in rows]
            avg=(sum(x[0] for x in ints)/4,sum(x[1] for x in ints)/4)
            published=interval(d['overall'][model][j])
            means.append({'model':model,'metric':field,'displayed_mean_average':str(sum(F(row[j]) for row in rows)/4),'dataset_mean_interval':words(avg),'published_overall_interval':words(published),'compatible':overlap(avg,published)})
        for label,row in list(zip(d['datasets'],rows))+[('Overall',d['overall'][model])]:
            x,y,z=interval(row[1]),interval(row[2]),interval(row[3]); summed=(x[0]+y[0],x[1]+y[1])
            totals.append({'model':model,'dataset':label,'input_plus_output_interval':words(summed),'total_interval':words(z),'compatible':overlap(summed,z)})
    need(len(means)==12 and len(totals)==15,'all predeclared checks')
    result={'complete':True,'event':p['event'],'scope':'published rounded means only; conditional consistency, not reproduction of raw runs or model quality','mean_checks':means,'token_sum_checks':totals,'incompatible_mean_checks':sum(not x['compatible'] for x in means),'incompatible_token_sum_checks':sum(not x['compatible'] for x in totals),'CPU_before_result':time.process_time()-c,'wall_before_result':time.monotonic()-t,'new_models_forwards_training_LLM_or_datasets':0}
    write_json(out/'RESULT.json',result)
    total=sum(x.stat().st_size for x in out.iterdir());need(total<=131072,'post-write aggregate bound')
    fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    print(json.dumps({'event':p['event'],'checks':27,'CPU_after_fsync':time.process_time()-c,'wall_after_fsync':time.monotonic()-t,'output_bytes':total}),flush=True)
    need(time.monotonic()-t<5 and time.process_time()-c<2,'post-flush budget')
    signal.alarm(0)

if __name__=='__main__': main()
