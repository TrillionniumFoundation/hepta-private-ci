"""Verify the persisted Calc and ART records against a fresh HIA-produced sheet proposal."""
import json
from contract import HERE,fixture,values,oracle,need,sha256
D=HERE.parent/'mobile_sheet'
art=json.loads((D/'ART.json').read_bytes())
desktop=json.loads((HERE/'CALC.json').read_bytes())
jvm=json.loads((D/'RESULTS.json').read_bytes())
msg,jobs,n=fixture()
target=[list(oracle(i,c,values())) for i,c in jobs]
native=art['result']
need(art['removed'] and not art['installed'] and art['valid']==2 and art['negative']==3)
need(art['equal_jvm'] and native['ok'] and native['restored_empty'] and native['replay_equal'])
need(art['stdout_sha256']==jvm['artifacts']['jvm.json']['sha256'])
need(art['jar_sha256']==jvm['artifacts']['HeptaSheet.jar']['sha256'])
need(jvm['frame_sha256']==desktop['frame_sha256']==art['input_sha256']==native['frame_sha256']==sha256(msg).hexdigest())
need(jvm['model_sha256']==desktop['model_sha256']==native['model_sha256']==msg[8:40].hex())
need(native['steps']==native['rollback_steps']==desktop['inputs']==len(jobs)==96)
need(desktop['user_documents']==0 and desktop['removed'] and desktop['restored'])
need(desktop['saves']==desktop['reopens']==3 and desktop['formula_reads']==576)
need(desktop['hia_calls']==n and target==desktop['results']==native['results'])
print(json.dumps(dict(matches=len(target),unique=len(set(jobs)),hia_calls=n,external_actions=0)))
