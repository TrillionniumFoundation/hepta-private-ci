"""Re-certify independently replayed prediction bytes before applying the guards."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import r_guard as guard
from mq_runner import file,check
EXPECT={"100":"dc69a257b10bd72203ff7071fd4e46b004353fdce45e190bea9945f62f81e8cb","1000":"30ad154caaa9244e04f30a9f4361d8640a98dbd2e5fff96d142157119f69671a","3000":"2e6f2eee1c9fcdec8e6d559764473a074d31d8a1495f4499c657bb604494780f","6334":"7465dc421fa3f6f174d15876972f22a2c10184d93ac11d97edabdda666ba8cbf"}
ORIGIN={"100":"47c2d8e859118c9ee3153f4ebbbe1bb50ab7f0805e0e670093c36077ca89a0bc","1000":"e299408e0d501fd95b3ebedd756381481dd6c23a82b4ddc1b60b1406c0500051","3000":"cd149b9a810d21b3bd41eeaa8c769689d660f971c3b1cc062c757de73dcac34f","6334":"cdca08a8b2911b411308db0c5cfbdd00b2b39f4bc31383e348d4b51028f6b9fc","base":"9c256d85aee407059bc5e2555d35268db9fdeae055d44edfe3e0be37bc136520","queries":"b4e72471fd34bee687b3d32fb4d07caa3bfe25620b1c030186d65242e043feed"}
def bind(bundle,output):
    source=bundle/'owner.json'
    capture=output/'seal.json'
    index=json.loads(source.read_bytes())
    evidence=json.loads(capture.read_bytes())
    check(index['blobs']==ORIGIN and file(source)==evidence['version'],'bank changed')
    check(evidence['program']=='425731888e56f6cc32f54936a87fa8d73d4776db74646211763bd041dc5926eb' and evidence['wire']=='e9cbc81fd3b4a6f0643d4648ee56c716a738dad7efe70474b72e13fb85c8028d','wrong parameter program')
    for k,pin in EXPECT.items():
        check(evidence['universe'][k]['predictions']==pin and file(output/(k+'.jsonl'))==pin,'replay mismatch')
        check(file(bundle/(k+'.json'))==ORIGIN[k],'input mismatch')
    check(all(file(bundle/(k+'.json'))==ORIGIN[k] for k in ('base','queries')),'projection mismatch')
    guard.SAVED=file(capture)
if __name__=='__main__':
    if sys.argv[1]=='capture':
        bank,prior,out=map(Path,sys.argv[2:])
        bind(bank,prior)
        result=guard.capture(bank,prior,out)
    elif sys.argv[1]=='grade':
        data,bank,prior,out=map(Path,sys.argv[2:6])
        bind(bank,prior)
        result=guard.grade(data,bank,prior,out,sys.argv[6])
    else:raise ValueError('mode')
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
