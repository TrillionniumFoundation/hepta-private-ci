"""Portable archive, frozen-word and exact aggregate verification; no model."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import tarfile


def sha(b):return hashlib.sha256(b).hexdigest()


def flat(m):
    n=m['network'];return [x for row in n['w1'] for x in row]+n['b1']+[x for row in n['w2'] for x in row]+n['b2']


def main():
    root=Path(__file__).resolve().parent
    manifest=json.loads((root/'MANIFEST.json').read_text())
    for e in manifest['files']:
        b=(root/e['path']).read_bytes();assert len(b)==e['bytes'] and sha(b)==e['sha256'],e['path']
    freeze=json.loads((root/'primary/EXECUTION_FREEZE.json').read_text())
    result=json.loads((root/'primary/RESULT.json').read_text())
    independent=json.loads((root/'independent/RESULT.json').read_text())
    assert result['status']=='COMPLETED' and result['model_calls']==96
    assert result['new_draws']==result['optimizer_calls']==result['owner_calls']==0
    assert result['freeze_sha256']==sha((root/'primary/EXECUTION_FREEZE.json').read_bytes())
    assert independent['status']=='PASS'
    inventory=json.loads((root/'INPUT_ARCHIVE_MANIFEST.json').read_text())
    with tarfile.open(root/'reproduction_inputs.tar.xz','r:xz') as archive:
        assert set(archive.getnames())=={e['path'] for e in inventory['files']}
        assert all(x.isfile() for x in archive.getmembers())
        data={e['path']:archive.extractfile(e['path']).read() for e in inventory['files']}
    for e in inventory['files']:assert len(data[e['path']])==e['bytes'] and sha(data[e['path']])==e['sha256']
    model=json.loads(data['inputs/TRAINED_MODEL.json']);before=flat(model)
    checked=[]
    for entry in freeze['candidates']:
        name=entry['label'];raw=data['candidates/'+name+'.json'];candidate=json.loads(raw)
        assert sha(raw)==entry['candidate']['sha256'] and len(raw)==entry['candidate']['bytes']
        after=flat(candidate);assert len(before)==len(after)==4324
        changed=[i for i,(a,b) in enumerate(zip(before,after)) if struct.pack('<d',a)!=struct.pack('<d',b)]
        assert changed==entry['changed_indices'] and len(changed)==entry['changed_words']
        diff=[abs(F(a)-F(b)) for a,b in zip(before,after)]
        assert sum(diff)==F(entry['l1_exact']) and max(diff)==F(entry['linf_exact'])
        old_non={k:v for k,v in model.items() if k!='network'}
        new_non={k:v for k,v in candidate.items() if k!='network'}
        assert old_non==new_non
        summary=result['models'][name]['summary']
        assert summary['states']==29215 and not summary['all_state_retention']
        assert F(summary['mean_root_gain']['hi'])<0 and summary['negative_states']>0
        checked.append({'program':name,'changed_words':len(changed),
                        'mean_upper_negative':True,'negative_states':summary['negative_states']})
    print(json.dumps({'status':'PASS','manifest_files':len(manifest['files']),
        'embedded_input_files':len(inventory['files']),'frozen_candidates':checked,
        'model_calls':0,'full_graph_audit_reexecuted':False,'native_reader_rebuilt':False}))


if __name__=='__main__':main()
