"""Hash actual invocation arrays, not the VM's static input_sha256 field."""
from pathlib import Path
from hashlib import sha256
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import pacoustic_data as d
from pacoustic_data import need
import pacoustic_field as f

def run(vm,path,cache,pin,metric,cap):
    source=d.SourceSet(vm)
    source.bind()
    from hia_action import choose_receipt
    data=d.load(cache,pin)
    bucket,_=d.split(path,data['valid'],stage='fit')
    evidence={}
    for name,folder in [('pmetric',metric),('pacap',cap)]:
        seal=json.loads((HERE/(name+'_seal.json')).read_bytes())
        need(d.file_sha(pin)==seal['cache'] and d.file_sha(HERE/(name+'.py'))==seal['fit'],'binding')
        model=d.checked(folder/'field.json',seal['model'])
        result=d.checked(folder/'out.json',seal['predictions'])
        w,c=model['models']['guard']
        static,inputs,transcript=sha256(),sha256(),sha256()
        observed=set()
        count=steps=0
        for key,rows in data.items():
            chosen=[r for i,r in enumerate(rows) if key!='valid' or bucket[i]==0]
            for x,r,a in zip(f.design(chosen)[1],chosen,result[key],strict=True):
                need([r['id'],r['pcm']]==a[:2],'order')
                p=r['old'][0]
                marks=[]
                for weights,t in ((model['initial'],1),(w,c[max(0,p)])):
                    args=[[x.tolist(),(-x).tolist()],weights,t,1]
                    receipt=choose_receipt(*args)
                    y=sum(u*v for u,v in zip(args[0][0],weights,strict=True))
                    tag=0 if y>=t else 1 if y<=-t else -1
                    need(receipt['program_sha256']==seal['vm']['program'] and
                         receipt['status']=='returned' and receipt['values']==[tag,y,-y],'values')
                    marks.append(tag==0)
                    static.update(bytes.fromhex(receipt['input_sha256']))
                    observed.add(receipt['input_sha256'])
                    inputs.update(d.encode(args))
                    transcript.update(d.encode([key,count,args,receipt['values'],receipt['steps']]))
                    count+=1
                    steps+=receipt['steps']
                need(a[2]['guard']==(p if all(marks) else -1),'gate')
        need(count==seal['vm']['calls']==4090 and steps==seal['vm']['steps']
             and static.hexdigest()==seal['vm']['inputs'],'VM comparison')
        evidence[name]=dict(calls=count,steps=steps,argument_stream=inputs.hexdigest(),
            transcript=transcript.hexdigest(),static=sorted(observed),previous=static.hexdigest())
    a,b=evidence.values()
    need(a['static']==b['static'] and len(a['static'])==1 and
         a['argument_stream']!=b['argument_stream'] and a['transcript']!=b['transcript'],'contrast')
    source.check()
    return evidence
if __name__=='__main__':
    print(d.encode(run(*map(Path,sys.argv[1:]))).decode(),end='')
