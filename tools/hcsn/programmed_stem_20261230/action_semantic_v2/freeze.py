from data import HERE,digest
import json
names=['data.py','head.py','native.py','evaluate.py','WEIGHTS.json','ROLE.hia.json','SPLIT_ZH.md','PROTOCOL_ZH.md',
       '../action_history/partition.py','../action_history/reader.py','../action_history/clock.py','../action_history/WEIGHTS.json',
       '../action_history/RESERVED.json','../action_native/probe.py','../action_native/DEPENDENCIES.json',
       '../action_recover/basis.py','../action_recover/holdout.py','../hia_theta.py']
if __name__=="__main__":
    lock={k:digest((HERE/k).read_bytes()) for k in names}
    b=json.dumps(lock,sort_keys=True,indent=2)+"\n"
    path=HERE/'LOCK.json'
    if not path.exists():path.write_text(b)
    if path.read_text()!=b:raise ValueError('source changed')
    print(digest(path.read_bytes()))
