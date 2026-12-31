"""Local-only GUI receipt and APK staging. Never opens a user's desktop or microphone."""
from pathlib import Path
import hashlib,json,sys,tempfile,types
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from organ import check,load,sha,E
from pairing import save,encode
def requests(out):
    auth=json.loads((out/'ISSUED.json').read_bytes())
    b=(out/'REQUEST.json').read_bytes()
    items=json.loads(b)
    check(sha(b)==auth['forecast'] and items['chosen']==auth['positions'])
    inputs=(out/'inputs.txt').read_bytes()
    check(sha(inputs)==auth['queries'] and inputs.decode('utf8').splitlines()==items['inputs'])
    check(len(items['cases'])==16 and len(items['inputs'])==16)
    for row,task in zip(items['cases'],items['inputs']):
        a,op,b,w=row
        check(op in ('+','-') and task==a+' | '+('增加' if op=='+' else '扣除')+' '+b)
    return items
def replace(src,a,b):
    check(src.count(a)==1,'template')
    return src.replace(a,b)
def fixture(path,pin,changes,extra=None):
    b=path.read_bytes()
    check(sha(b)==pin,'fixture')
    src=b.decode('utf8')
    for a,text in changes:src=replace(src,a,text)
    ns={'__file__':str(path),'__name__':'frozen'}
    if extra:ns.update(extra)
    exec(compile(src,str(path),'exec'),ns)
    return ns
FOLLOW='def41d1db01e2480dc7b884c0d68cf145be5c49c'
def batches(out):
    items=requests(out)
    ix=items['indices']
    check(len(ix)==len(set(ix))==len(items['answers'])==len(items['proposals'])==328)
    all_cases=[];lines=[]
    for i,a,t in zip(ix,items['answers'],items['proposals'],strict=True):
        start,act=t.split(' | ')
        word,n=act.split()
        check(word in ('增加','扣除') and 0<=int(n)<10 and int(start)==40+(13*i+7)%50)
        all_cases.append([start,'+' if word=='增加' else '-',n,str(a)])
        lines.append(t)
    order=sorted(range(len(ix)),key=lambda j:(sha((FOLLOW+'/'+str(ix[j])).encode('ascii')),ix[j]))
    keep=[];groups=set()
    for j in order:
        if ix[j]//10 in groups:continue
        keep.append(j)
        groups.add(ix[j]//10)
        if len(groups)==16:break
    check(len(keep)==16)
    def subset(js):
        return dict(cases=[all_cases[j] for j in js],inputs=[lines[j] for j in js],chosen=[ix[j] for j in js])
    second=subset(keep)
    first=subset([ix.index(i) for i in items['chosen']])
    check(all(first[k]==items[k] for k in first))
    return [first,second]+[subset(list(range(i,min(i+56,len(ix))))) for i in range(0,len(ix),56)]
def office(work,epc,out,j):
    items=batches(out)[j]
    mod=fixture(E/'joint_desktop/desktop.py','1a16c0b2e4565f22bb20479b67d79f3079f3b2cb5025f1c8a15a996dbf2b9485',
                [('raw,method=ui.edit(expected)',"raw,method=ui.edit(report['calc_results'])")])
    response=mod['run'](items['cases'])
    print(j,response['ok'],response['stage'],response['error'],response['calc_matches'],response['xedit_matches'],response['cleanup'],flush=True)
    check(response['ok'] and response['cleanup'] and response['calc_results']==response['xedit_results'],'office GUI')
    u=load(epc,out)
    pcm=[]
    with u.base.run(work) as (_,solve,speak,_):
        for expr,stored in zip(items['inputs'],response['xedit_results'],strict=True):
            z=int(stored)
            check(solve(expr)==z)
            wave=speak(z)
            pcm.append(dict(samples=len(wave),sha256=sha(wave.tobytes())))
    save(out/('GUI'+str(j)+'.json'),encode(dict(report=response,rendered=pcm,chosen=items['chosen'])))
    print('rendered',len(pcm),sum(r['samples'] for r in pcm),flush=True)
def stage(work,epc,out,j):
    check(j in (0,1))
    items=batches(out)[j]
    inputs=('\n'.join(items['inputs'])+'\n').encode()
    check(inputs.decode('utf8').splitlines()==items['inputs'],'lines')
    sys.path.insert(0,str(E/'joint_emit'))
    u=load(epc,out)
    path=E/'joint_emit_android/build.py'
    mod=fixture(path,'0e8be4be835bb2d051f18fe83bd17399c41b15146c5ba9d32c8f2c085e216b82',[
        ('payload=fields(folder)','payload=unit.epc'),
        ("inputs=(D/'inputs.txt').read_bytes()","inputs=given"),
        ('model=reader(folder,6)','model=unit.base.emitter'),
        ('len(aliases)==24',"aliases<=set(['增加','扣除'])")
    ],{'unit':u,'given':inputs})
    dst=out/('test'+str(j))
    dst.mkdir(exist_ok=True)
    check(not any(dst.iterdir()),'existing package')
    mod['build'](work,out,dst)
    ref=json.loads((dst/'reference.json').read_bytes())
    check(ref['answers']==[int(row[-1]) for row in items['cases']])
if __name__=='__main__':
    fn={'office':office,'stage':stage}[sys.argv[1]]
    fn(*map(Path,sys.argv[2:5]),int(sys.argv[5]))
