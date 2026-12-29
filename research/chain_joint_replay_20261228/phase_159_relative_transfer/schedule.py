from pathlib import Path
import json,hashlib,sys,subprocess,time
HERE=Path(__file__).resolve().parent
def load(name):return json.loads((HERE/name).read_bytes())
def require(x,why):
    if not x:raise ValueError(why)
def schedule(folder,part):
    w=Path(folder).resolve()
    if part=='rank':w.mkdir(mode=0o700)
    versions=load('rog.json')['rows']
    require(versions==load('desktop.json')['rows'],'disagree')
    x=load('features.json')
    log=w/'journal.jsonl'
    processes=[]
    def invoke(index,mode,level,revision,**details):
        data=dict(index=index,mode=mode,level=level,revision=revision,versions=versions,**details)
        if mode=='read':data['features']=x
        arg=json.dumps(data,sort_keys=True,separators=(',',':')).encode()
        command=[sys.executable,'-IBO',str(HERE/'use.py')]
        response=subprocess.run(command,input=arg,capture_output=True,cwd=w,timeout=30)
        event=dict(phase=part,request_sha256=hashlib.sha256(arg).hexdigest(),code=response.returncode,
                   output=response.stdout.decode(),error=response.stderr.decode(),utc_ns=time.time_ns())
        with log.open('a')as f:f.write(json.dumps(event,sort_keys=True)+'\n')
        require(response.returncode==0 and not response.stderr,str(event))
        ans=json.loads(event['output'])
        processes.append(ans)
        return ans
    if part=='rank':
        head,body=load('fetch0.json'),load('fetch1.json')
        prior=None
        for i in range(3):
            want=invoke(i,'part','TOP1',i,frame=head[i])
            require(want['next_part']=='body','next')
            if i:invoke(i-1,'read','TOP1',i)
            got=invoke(i,'part','TOP1',i,frame=body[i])
            require(got['next_part']is None and got['framed']+want['framed']==1281,'body')
            invoke(i,'switch','TOP1',i+1,expected=prior)
            prior=[i,'TOP1',i+1]
            report=invoke(i,'read','TOP1',i+1)
            require(report['next']==['offset',versions[i]['offset'],514],'pending')
        invoke(1,'switch','TOP1',4,expected=prior)
        invoke(1,'read','TOP1',4)
        invoke(2,'switch','TOP1',5,expected=[1,'TOP1',4])
        invoke(2,'read','TOP1',5)
    elif part=='restore':
        offsets=load('fetch2.json')
        prior=[2,'TOP1',5]
        for step,i in enumerate((2,1,0)):
            revision=6+step
            got=invoke(i,'part','RESTORE',revision-1,frame=offsets[i])
            require(got['framed']==554 and got['next_part']is None,'offset')
            invoke(prior[0],'read',prior[1],prior[2])
            invoke(i,'switch','RESTORE',revision,expected=prior)
            prior=[i,'RESTORE',revision]
            require(invoke(i,'read','RESTORE',revision)['next']is None,'full')
        invoke(2,'switch','RESTORE',9,expected=prior)
        invoke(2,'read','RESTORE',9)
    else:raise ValueError(part)
    print(part,len(processes),sum(z.get('framed',0)for z in processes),len(set(z['pid']for z in processes)))
if __name__=='__main__':schedule(*sys.argv[1:])
