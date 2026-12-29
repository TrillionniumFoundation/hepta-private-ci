"""Extend Q by exactly one forecast and four outcomes. No raw observation export."""
from pathlib import Path
import sys,inspect,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'q'))
import series,oracle
from series import canonical,sha,score,PLAN,SOURCE
from unittest.mock import patch
THIRD='af621f0c363c07c46ef0b885379aadeb50cc50ffcef247abe7a2866238c6acdd'
def once(code,x,y):
    assert code.count(x)==1,(x,code.count(x))
    return code.replace(x,y)

def read(source):
    assert sha((HERE/'PLAN_ZH.md').read_bytes())==THIRD
    old=series.read(source)
    with patch.object(series,'ORIGINS',(31,35,39)):
        new=series.read(source)
    assert new['rows'][:2]==old['rows']
    origin=new['rows'][2]
    b=b'fixture.ett.ot.up.v1\0'+bytes.fromhex(SOURCE)+bytes.fromhex(THIRD)
    origin['commitment']=sha(b+(39).to_bytes(8,'big')+bytes(origin['bits']))
    return dict(new,third_plan=THIRD)

def reference(repo,assets,source,size):
    import long_local
    data=read(source)
    assert json.loads((HERE/'SERIES.json').read_bytes())==data
    prior=json.loads((HERE.parent/'q'/(size+'.json')).read_bytes())
    s=sum(data['rows'][1]['bits'])
    second=json.loads(prior['rows'][1]['record'])
    assert score(second['scores_q24'][8],s)<score(second['alternate_q24'],s)
    def local(*args,**kwargs):
        code=inspect.getsource(original)
        code=once(code,'g,t=divmod(i,LENGTH//2)','g,t=int(i==1),0')
        code=once(code,'dict(generation=g+1,index=t+1','dict(generation=i+1,index=t+1')
        space=dict(vars(long_local))
        exec(compile(code,'three_layer_scan','exec'),space)
        return space['local'](*args,**kwargs)
    original=long_local.local
    code=inspect.getsource(oracle.records)
    code=once(code,"patch.object(long_local,'LENGTH',2)","patch.object(long_local,'LENGTH',3)")
    code=once(code,'now=[base,child][i]','now=[base,child,base][i]')
    code=once(code,'alt=readouts(base,v)[0]','alt=readouts(child if i==2 else base,v)[0]')
    code=once(code,'prompt=canonical(dict(size=size,input_q24=x,weights=ids[i][0],heads=ids[i][1],generation=i+1))',
              'prompt=canonical(dict(size=size,input_q24=x,weights=ids[i%2][0],heads=ids[i%2][1],generation=i+1))')
    space=dict(vars(oracle),read=read,HERE=HERE)
    exec(compile(code,'three_reference','exec'),space)
    with patch.object(long_local,'local',local):
        result=space['records'](repo,assets,source,size)
    assert prior['rows']==result['rows'][:2] and prior['bank']==result['bank']
    return group(result)

def group(result):
    prompts=[json.loads(x['prompt'][5:]) for x in result['rows']]
    for key in ('weights','heads'):
        prompts[2][key]=sha(canonical([prompts[i][key] for i in range(2)]))
    result['rows'][2]['prompt']='HCSN '+canonical(prompts[2]).decode()
    return result

if __name__=='__main__':
    if len(sys.argv)==2:
        data=read(Path(sys.argv[1]))
    else:
        repo=Path(sys.argv[1]).resolve()
        sys.path.insert(0,str(repo/'tools/hcsn/int01_wide_20261229'))
        data=reference(repo,Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    print(json.dumps(data,sort_keys=True,indent=2))
