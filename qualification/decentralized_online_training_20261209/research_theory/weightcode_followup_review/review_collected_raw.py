#!/usr/bin/env python3
"""Verify returned raw timing/census artifacts; reconstruct the same known child.

No forward, training, program replay, candidate generation or selection occurs.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
PREP=ROOT/'circuit_audit/weightcode_preparation'
ARCHIVE_SHA='a5ab1899ca02cdd1b0a88d4eec61f8448b0a7c380284caa069b4c504378e3ffa'
PARENT='9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc'
CHILD='6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0'
DELTA='8057047b4015f31fd76ebc03411d0e5f8e0bac37ed747bdfe63354329fc3c005'


def sha(raw):return hashlib.sha256(raw).hexdigest()


def canonical(arrays):
    h=hashlib.sha256()
    for name,v in sorted(arrays.items()):
        h.update(name.encode()+b'\0'+v.dtype.str.encode()+b'\0'+','.join(map(str,v.shape)).encode()+b'\0'+v.tobytes(order='C'))
    return h.hexdigest()


def identity(arrays):
    return {name:{'dtype':v.dtype.str,'shape':list(v.shape),'values':int(v.size),
                 'c_order_bytes':v.nbytes,'c_order_sha256':sha(v.tobytes(order='C'))} for name,v in arrays.items()}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
    a=parser.parse_args();out=a.out.absolute();out.mkdir(parents=True,exist_ok=False)
    watched={}
    def raw(path):
        p=Path(path);b=p.read_bytes();watched[str(p)]=b;return b
    def read(path):return json.loads(raw(path))
    def arrays(path):
        with np.load(io.BytesIO(raw(path)),allow_pickle=False) as z:
            return {k:np.ascontiguousarray(z[k]) for k in z.files}
    package=PREP/'ABBA_CENSUS_RAW_V1.zip';b=raw(package)
    assert len(b)==468229 and sha(b)==ARCHIVE_SHA
    root=PREP/'abba_census_raw_originals'
    m=read(root/'RAW_COLLECTION_MANIFEST.json');assert len(m['files'])==79
    assert all(m[k]==0 for k in ('model_forward_calls','backward_calls','optimizer_steps'))
    expected={x['path'] for x in m['files']}|{'RAW_COLLECTION_MANIFEST.json'}
    assert len(expected)==80
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        assert len(z.infolist())==80 and set(z.namelist())==expected
        for name in z.namelist():
            p=Path(name);assert not p.is_absolute() and '..' not in p.parts and str(p)==name
            assert z.read(name)==raw(root/name)
    for rec in m['files']:
        b=watched[str(root/rec['path'])]
        assert rec['unchanged'] is True and len(b)==rec['bytes']
        assert sha(b)==rec['sha256_before']==rec['sha256_after']
    for name in ('RESULT.json',*(f'run_{i:02d}_{label}/{part}' for i,label in enumerate('ABBAABBA',1)
                  for part in ('UPDATE_RECORD.json','OBSERVATION.json'))):
        assert raw(root/'interleaved_v1_once_001'/name)==raw(ROOT/'weightcode_interleaved_timing/originals'/name)
    assert raw(root/'census_v1_once_001/CENSUS_RESULT.json')==raw(ROOT/'weightcode_census/originals/CENSUS_RESULT.json')
    pins=read(ROOT/'weightcode_optimization/REPLAY_INPUT_PINS.json')
    full=PREP/'official/full_originals'
    timing=read(ROOT/'weightcode_interleaved_timing/originals/RESULT.json')
    for name,rec in pins['source_files'].items():
        data=raw(full/'source-snapshot'/name)
        blob=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        assert blob==rec['git_blob_sha1']
        remote=timing['source_identity']['files'][name]
        assert len(data)==remote['bytes'] and sha(data)==remote['sha256'] and blob==remote['git_blob_sha1']
    for name,rec in pins['hf_files'].items():
        data=raw(full/'downloads/hf'/name);assert len(data)==rec['bytes'] and sha(data)==rec['sha256']
    assert sha(raw(full/'downloads/hf/SHA256SUMS'))==pins['hf_sha256sums_sha256']
    protocol=read(ROOT/'weightcode_bp_comparison/PROTOCOL.json')
    for name,expected_sha in protocol['raw_scan_files'].items():assert sha(raw(full/'downloads/scan'/name))==expected_sha
    parent_path=full/'downloads/hf/weights/instances/ncc5c260f/model.npz'
    parent=arrays(parent_path);assert len(parent)==70 and all(v.dtype.str=='<f4' for v in parent.values())
    assert canonical(parent)==PARENT and sum(v.size for v in parent.values())==803975
    reference=raw(full/'runs/20261209T104907.371236Z/replay/run/out/deltas.npz');assert sha(reference)==DELTA
    new_delta_rows=[]
    for i,label in enumerate('ABBAABBA',1):
        p=root/'interleaved_v1_once_001'/f'run_{i:02d}_{label}'/'program_run/out/deltas.npz'
        data=raw(p);assert data==reference
        new_delta_rows.append({'position':i,'program':label,'bytes':len(data),'sha256':sha(data),'full_npz_bytes_equal_original':True})
    with np.load(io.BytesIO(reference),allow_pickle=False) as z:deltas={k:np.ascontiguousarray(z[k]) for k in z.files}
    patch=read(full/'runs/20261209T104907.371236Z/replay/patch/derived_patch.json')
    assert patch['schema']=='weightcode.patch.v0' and patch['parent_sha256']==PARENT and len(patch['ops'])==3
    assert set(deltas)=={op['tensor'] for op in patch['ops']}
    child={k:v.copy(order='C') for k,v in parent.items()}
    for op in patch['ops']:
        assert op['op']=='add_dense'
        name=op['tensor'];path=full/'runs/20261209T104907.371236Z/replay/patch'/op['delta']
        value=np.load(io.BytesIO(raw(path)),allow_pickle=False)
        assert value.dtype.str=='<f8' and value.shape==parent[name].shape and value.tobytes()==deltas[name].tobytes()
        # Exactly the fixed executor's one add_dense per touched tensor:
        # float64 workspace, cast once to float32, preserve unchanged parent bits.
        updated=(parent[name].astype(np.float64)+value).astype(np.float32)
        np.copyto(updated,parent[name],where=updated==parent[name]);child[name]=updated
    child_identity=identity(child);assert canonical(child)==CHILD
    changes={name:int(np.count_nonzero(v!=parent[name])) for name,v in child.items()}
    assert {k:v for k,v in changes.items() if v}=={'tok_emb.weight':128,'head.weight':128,'head.bias':1}
    reported_candidate=read(PREP/'candidate/evidence_originals/candidate_v1_once_001/CHILD_PARAMETER_IDENTITY.json')
    assert reported_candidate['canonical_sha256']==CHILD and reported_candidate['tensors']==child_identity
    for i,label in enumerate('ABBAABBA',1):
        reported=read(root/'interleaved_v1_once_001'/f'run_{i:02d}_{label}'/'CHILD_PARAMETER_IDENTITY.json')
        assert reported['canonical_sha256']==CHILD and reported['complete_child_bytes_equal'] is True
        assert reported['tensors']==child_identity
    # Bind the census's original raw grammar to independent command/action checks.
    tasks=raw(full/'downloads/scan/tasks.txt').decode()
    parsed={}
    for line in tasks.splitlines():
        assert line.startswith('IN: ') and ' OUT: ' in line
        command,actions=line[4:].split(' OUT: ');assert command not in parsed
        parsed[command]=actions.split()
    assert len(parsed)==20910
    command_list=raw(root/'census_v1_once_001/COMMANDS.txt').decode().splitlines()
    assert sorted(parsed)==command_list
    # Compare every official target directly to the saved gold, without a model.
    class_names=('I_WALK','I_LOOK','I_RUN','I_JUMP','I_TURN_LEFT','I_TURN_RIGHT','END')
    for first in range(0,20910,512):
        z=arrays(root/'census_v1_once_001/chunks'/f'{first:05d}.npz')
        for j,row in enumerate(z['gold']):
            command=command_list[first+j];start=2+len(command.split());g=row[start:start+48].tolist()
            expected_actions=parsed[command]
            assert [class_names[v] for v in g]==expected_actions+['END']*(48-len(expected_actions))
    for path,data in watched.items():assert Path(path).read_bytes()==data
    result={'schema':'weightcode-timing-census-collected-raw-independent-review-v1',
        'reviewer_sha256':sha(Path(__file__).read_bytes()),'raw_archive_sha256':ARCHIVE_SHA,'raw_archive_members':80,
        'indexed_files_verified_whole_bytes_and_before_after_sha':79,'all_original_bytes_unchanged_during_review':True,
        'full_official_source_raw_files_locally_rehashed':len(pins['source_files']),
        'full_official_hf_assets_locally_rehashed':len(pins['hf_files']),
        'full_official_scan_files_locally_rehashed':len(protocol['raw_scan_files']),
        'all_20910_saved_gold_rows_equal_original_tasks_txt':True,
        'eight_new_raw_deltas':new_delta_rows,'same_known_child_reconstructions':1,
        'why_one_reconstruction_suffices':'All eight raw delta NPZ files equal the reference byte for byte; same fixed raw parent and same deterministic three add_dense operations.',
        'parent_canonical_sha256':canonical(parent),'reconstructed_child_canonical_sha256':canonical(child),
        'child_tensor_count':len(child),'changed_values':sum(changes.values()),
        'all_eight_70_tensor_c_order_identities_equal_reconstructed_child':True,
        'child_npz_files_for_eight_runs_not_claimed_to_exist':True,
        'new_program_replays':0,'new_model_forwards':0,'new_optimizer_steps':0,'new_candidate_selection':False}
    with (out/'RAW_CUSTODY_AND_CHILD_INDEPENDENT_REVIEW.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
