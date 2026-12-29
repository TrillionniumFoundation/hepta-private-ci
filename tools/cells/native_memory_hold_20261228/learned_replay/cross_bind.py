"""Bind saved learned-decision evidence to native bytes, without new native calls."""
import gzip
import hashlib
import json
from pathlib import Path
import struct
import time
import traceback

REPO=Path(__file__).resolve().parents[4]
SOURCE=REPO/'research/cell_rsi_audit_20261228/memory_hold'
ROOT=REPO/'research/cell_rsi_audit_20261228/native_memory_hold/learned_replay_1'


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def read(path):
    return json.loads(path.read_bytes())


def main():
    out=ROOT/'posthoc_binding_1';out.mkdir(exist_ok=False)
    started=time.perf_counter()
    try:
        manifest=read(ROOT/'public/PUBLIC_MANIFEST.json')
        def restore(name):
            item=next(row for row in manifest['files'] if row['logical_path']==name)
            payload=b''.join((ROOT/'public'/piece['path']).read_bytes() for piece in item['parts'])
            if item['encoding']=='gzip':
                payload=gzip.decompress(payload)
            assert identity(payload)==item['public']==item['original']
            return payload
        native_bytes=restore('qualification_1/replay/RESULT.json')
        native=json.loads(native_bytes)
        provenance_path=SOURCE/'replay/EPISODE_LAYOUT.json'
        provenance=read(provenance_path)
        assert identity(provenance_path.read_bytes())['sha256']=='d40762bbc879fda83357f14b76f1fb16604020e73cb185619d129c0ac19c360c'
        assert identity((SOURCE/'verify_replay.py').read_bytes())['sha256']==provenance['verifier_sha256']
        assert native['model_sha256']==provenance['model_sha256']
        assert native['freeze_sha256']==provenance['freeze_sha256']
        assert native['total_native_calls']==provenance['total_records']==50084
        assert native['mismatch_count']==provenance['mismatches']==0
        rows=[]
        for item,origin in zip(native['profiles'],provenance['profiles'],strict=True):
            name=item['profile'];assert name==origin['profile']
            assert item['input']==origin['input'] and item['records']==origin['records']
            assert item['counts']==origin['operation_counts']
            request=restore('qualification_1/replay/'+name+'/REQUESTS.bin')
            returns=restore('qualification_1/replay/'+name+'/RETURNS.bin')
            source_manifest_path=SOURCE/'replay'/(name+'.manifest.json')
            assert identity(source_manifest_path.read_bytes())==item['manifest']
            source_manifest=read(source_manifest_path)
            for part in source_manifest['chunks']:
                assert identity((SOURCE/part['path']).read_bytes())=={key:part[key] for key in ('bytes','sha256')}
            source_bytes=b''.join((SOURCE/part['path']).read_bytes() for part in source_manifest['chunks'])
            records=list(struct.iter_unpack('<QQQqQ',source_bytes))
            actual=list(struct.iter_unpack('<Q',returns))
            actual_inputs=list(struct.iter_unpack('<QQQq',request))
            assert len(records)==len(actual)==len(actual_inputs)==item['records']
            for record,input_words,output_word in zip(records,actual_inputs,actual,strict=True):
                assert record[:4]==input_words and record[4]==output_word[0]
            episodes=[]
            for episode in origin['episodes']:
                reset=episode['reset_record_index'];last=episode['last_event_record_index']
                assert actual_inputs[reset]==(episode['reset_prior_packed_state'],2,0,0)
                assert actual[reset][0]==episode['initial_packed_state_after_reset']==0
                state=actual[last][0]
                assert state==episode['final_packed_state']
                address=episode['query_address']
                assert (state >> (32+address)) & 1
                payload=int.from_bytes(state.to_bytes(8,'little')[2*address:2*address+2],'little',signed=True)
                assert payload==episode['final_selected_payload_q12']
                target=episode['legitimate_target_q12']
                episodes.append(dict(base_episode=episode['base_episode'],native_final_state=state,
                    selected_payload_q12=payload,legitimate_target_q12=target,payload_matches_target=payload==target))
            rows.append(dict(profile=name,records=len(records),operations=item['counts'],episodes=episodes,
                stored_payload_target_mismatches=sum(not e['payload_matches_target'] for e in episodes),
                native_request_identity=identity(request),native_return_identity=identity(returns)))
        result=dict(schema='hepta.native-memory-hold.posthoc-cross-binding.v1',status='passed',
            native_result_identity=identity(native_bytes),provenance_identity=identity(provenance_path.read_bytes()),
            verifier_identity=identity((SOURCE/'verify_replay.py').read_bytes()),
            binding_program_identity=identity(Path(__file__).read_bytes()),
            model_sha256=native['model_sha256'],freeze_sha256=native['freeze_sha256'],profiles=rows,
            exact_native_source_pairs=50084,new_native_calls=0,new_training_steps=0,new_test_streams=0,
            wall_seconds=time.perf_counter()-started,
            scope='Posthoc binding of existing raw records. Preserving a misclassified write does not repair event selection.')
        (out/'RESULT.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
        print(json.dumps(dict(status='passed',exact_pairs=50084,stored_target_mismatches=[r['stored_payload_target_mismatches'] for r in rows])))
    except BaseException:
        (out/'FAILURE.txt').write_text(traceback.format_exc())
        raise


if __name__=='__main__':
    main()
