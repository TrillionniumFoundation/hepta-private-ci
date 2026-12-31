import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run import report
WORDS=['放回','discounted','收到','加了','拿走','已用','新增','放入','removing','找回']
if __name__=='__main__':
    tests={}
    for key,L,d in (('05',30,2048),('10',38,2560)):
        for edition in range(3):
            ids=[0,29*d+811,29*d+2047,L*d,d*(32 if key=='05' else 64)-1] if edition==2 else None
            a=report(key,edition,ids,WORDS if edition else None)
            tests[key+str(edition)]=a
            print(key,edition,a['tensor'],file=sys.stderr,flush=True)
    print(json.dumps(tests,ensure_ascii=False,sort_keys=True,indent=1))
