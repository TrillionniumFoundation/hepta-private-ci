"""Frozen full-horizon private-input launcher; no dependency installation."""
import os
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[name]='1'
import hashlib
import io
import json
import struct
import sys
import zipfile
from pathlib import Path
PROTOCOL = json.loads('{"CVaR_alpha":"19/20","accounting_revision":{"bytes":1155,"sha256":"3a3763059fd1bbfa8b2632a69f11de29a98bc4436c13c605867df4f11e429a0b"},"all_action_tree_nodes_per_root":[480,204,61],"alpha_reference_heads":[{"bytes":31281,"sha256":"2670a3938d155b676721a70e4ef8d410af0ef1a94d2e4ad2052a2896011dac81"},{"bytes":27149,"sha256":"98001c9a71d3682f41e7a0a0371639d618f12240f43d19fe6ee99fd8499a6296"},{"bytes":32360,"sha256":"3a0d39ebb6a99e52e1ac66d9fa2de19183c7045d7a7a523fe975245c29fc853c"}],"alpha_reference_protocol":{"bytes":3662,"sha256":"f9a127179ddd50f4e5c4c74791d77b052fd75c033db6a73deca7628fc515769d"},"alpha_reference_result":{"bytes":7070,"sha256":"5a8df3ac62a192464d88b9af526fc9f0f3cbfa5a5612660f66bedc4f80ef6c8b"},"arithmetic_revision":3,"artifacts":["SUMMARY.json","RESULT.json","PROGRAM.private.json","PARAMETERS.q48le","REFERENCE_VALUES.private.json"],"belief_indices":[0,32,33,34],"canonical_fee_keys":{"bytes":17424,"sha256":"8da638971815c84cc05ea390c8d7b18688255a453a710d15f13143acf800bdfe"},"cost_per_inclusive_decision":"1/100","deadline_tick":6,"dimensions":33,"environment_revision":2,"eta":"84307385024375687/72057594037927936","fixed_case_count":12,"full_depths":[6,5,4],"gamma":"1/4","graph_layout":"all reachable exact fee/control nodes; groups cover all primitive scalars; no input-selected pruning","input_archive":{"bytes":245814,"sha256":"080146ba74b94df83963f28bb16e4f34ab87df0d0e9b319cd4d4d1adc0bddedd"},"input_files":20,"input_manifest":{"bytes":2222,"sha256":"b187f7d892fcd61c1e2b1de9d8881fe3144f52569e7ca3c9e6709bed3162bd88"},"input_uncompressed_bytes":381424,"integer_kernel":{"LRU_vectors":1024,"operation_bits":262208,"pack_denominator_bits":65536,"pack_numerator_bits":131072},"kernel_semantics":"exact common-denominator integer matvec/dot; original Bayes normalization retained","lambda_hinge":"5","limits":{"AS":2147483648,"CPU_hard":520,"CPU_soft":500,"Fraction_bits":65536,"all_science_artifacts":20971520,"collect_total":67108864,"control_nodes":512,"emission_groups":24,"factored_query_dispatches":12000,"official_attestations":131072,"per_file":4194304,"primitive_scalars":58015,"wall":540},"model":{"bytes":172222,"sha256":"da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"},"no_new_E6_Actor_calls":true,"no_new_confirm256_or_external512_reads":true,"no_new_flattened_alpha":true,"no_new_worlds":true,"no_training_gradients":true,"original_circuit_qualification":{"bytes":1383,"sha256":"100e71143d885ae7c9f0658021558878633f6a862b49523955ae2e608c6d1cd5"},"output_regime":"complete artifacts required; partial cases retained but cannot qualify full task","parameter_layout":"16byte HPTFCQ48/u32 scalarcount/u32 scale48; little-endian i64 lower/upper per scalar","predecessor_unexecuted":{"bytes":701,"sha256":"ebe2920c3e2c0367718f2128603236533acac2d97ae71492bd2b6c034238afb8"},"reference_law":"exact row-normalized F64 checkpoint transitions/confusion; new arithmetic reference","request_id":"wsp25-7b12-factored33-full-horizon-v3","roots":[{"fee":"0","label":"initial","state":0},{"fee":"4548635623644201/36028797018963968","label":"pending","state":1},{"fee":"2386907802506363/18014398509481984","label":"broken","state":5}],"schema":"hepta-factored-full-horizon-contract-v3","scope":"same first old world; fixed-eta new factorized architecture; no full177 quality claim","source_files":{"CONTRACT.zh.md":{"bytes":2411,"sha256":"0cc87ccaf2ac38cf046d98843c4959c06811e653906f55c46e8b421de537805b"},"MATHEMATICS.zh.md":{"bytes":2443,"sha256":"a737fc5d70b179a9d97ffb36be1476e8577b31ee2d7b9cb797ce375895af1b54"},"circuit.py":{"bytes":8407,"sha256":"28293f51e5cf1cfd11435ce30029183e7233923e14165e6ed8ddd03f5863abd8"},"driver.py":{"bytes":16559,"sha256":"682d56bbc78eeb62b722602e761c1478dad5114bda41c74d44f6cfccfb7f5fab"},"fast_compiler.py":{"bytes":933,"sha256":"a06b0e3b8e261e73fed8e40e7598ddffef918cb6261e16c79b23c1ef74969385"},"freeze.py":{"bytes":4982,"sha256":"a9dfda015bd101bc1d589bd91d09220770a732c6fc06ef21da11dabe1061de7d"},"launcher.py.in":{"bytes":2637,"sha256":"0b083fb1d45b1f85d4689343ec1f106b804eaaf8312b81fbc4c87f7f30a6b6f3"},"qualify_kernel.py":{"bytes":3818,"sha256":"1a0f41a46df0233d8da525ae5fccee0a86ecbe98db5733e3edd9ea750937ed5d"},"rational_kernel.py":{"bytes":4565,"sha256":"a0b2436ab2f40e7f26a242323a348f8b9d7197c09d3a5ef04555701ad3619d9e"}},"static_structure":{"bytes":1357,"sha256":"800457dc8295a08970872c1de0491da1c0dd5ea24f5b953be2d7dc8fafb45a24"},"status_at_freeze":"new arithmetic synthetic qualification complete; zero v3 real evaluations","synthetic_protocol":{"bytes":543,"sha256":"835f2a9b5a00283410aa7932bb0b81cac31ce6319eb9e6e9b8e57f3edad1e8b8"},"synthetic_qualification":{"bytes":3068,"sha256":"cbe70ca217d615776bb3eec00830539ab99336079c31ed8c48c1ee5de4c092c6"},"theory":{"bytes":7233,"sha256":"113f6ec4cb5064682e0f6a108c166e245c3b8d2355afe3845aa01310be441b5f"},"v2_collection_receipt":{"bytes":25839,"sha256":"09add7b81ba3ece2fd498019e071318e7ff47cd7e316e8284f0f72bbc1440079"},"v2_completed_references":{"bytes":4209,"sha256":"fa2bef9c0f26262e2069761d4616e2e7451eb31d57e3213885a1a5edda295ab2"},"v2_exact_parameter_stream_sha256":"4be11a2ce771cdd0c1324935599093fe3a68f26a0ad6ca34983b00771e0fd7ab","v2_failure_result":{"bytes":7293,"sha256":"d4c0c6e07e8f6bc2d8bdc084e0ebe15fd983b721d9d5120d5769442bc0cf5f6a"},"v2_parameter_artifact":{"bytes":253472,"file":"PARAMETERS.q48le","sha256":"2564e43d99f4a66da5a67cb5638939d09afbbb04d442988f3315f525f65b2785"},"v2_protocol":{"bytes":4367,"sha256":"0151fca5ed1e6e12bcd601ea16e8cf75e1c39104ffbbf225c5e11deebcb721aa"},"v2_transfer_receipt":{"bytes":2670,"sha256":"006515a2ab59d42d4f10b063ddc733217b86b401cb35e2cb83690675227f6116"},"world":{"bytes":9385,"sha256":"9fb615df35aefefc6bee1c24ea99f0a823695eb2e123b5fd308f682c26e35260"}}\n')


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def bootstrap():
    started=False
    try:
        source=Path('../inputs/FACTORED_INPUT.private.zip')
        assert not source.is_symlink() and source.stat().st_size<=4*1024**2
        raw=source.read_bytes()
        assert pin(raw)==PROTOCOL['input_archive']
        folder=Path('.factored_stage');folder.mkdir(exist_ok=False)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            assert len(archive.infolist())==PROTOCOL['input_files']<=20
            assert sum(x.file_size for x in archive.infolist())<=8*1024**2
            metadata=archive.read('MANIFEST.json')
            assert pin(metadata)==PROTOCOL['input_manifest']
            manifest=json.loads(metadata)['files']
            assert set(archive.namelist())==set(manifest)|{'MANIFEST.json'}
            for name,expected in manifest.items():
                path=Path(name);assert not path.is_absolute() and '..' not in path.parts
                body=archive.read(name);assert pin(body)==expected and len(body)<=4*1024**2
                target=folder/path;target.parent.mkdir(parents=True,exist_ok=True)
                with target.open('xb') as stream:stream.write(body);stream.flush();os.fsync(stream.fileno())
        sys.path.insert(0,str((folder/'code').resolve()))
        import driver
        started=True
        return driver.main(PROTOCOL,folder)
    except BaseException as error:
        if not started:
            result=dict(schema='hepta-factored-bootstrap-failure-v1',completed=False,
                error=repr(error),actual_scientific_compilations=0,new_Actor_calls=0,new_gradients=0,new_worlds=0)
            for name in ('SUMMARY.json','RESULT.json','PROGRAM.private.json','REFERENCE_VALUES.private.json'):
                with Path(name).open('xb') as stream:stream.write((json.dumps(result)+'\n').encode());stream.flush();os.fsync(stream.fileno())
            with Path('PARAMETERS.q48le').open('xb') as stream:
                stream.write(struct.pack('<8sII',b'HPTFCQ48',0,48));stream.flush();os.fsync(stream.fileno())
        print(json.dumps(dict(bootstrap_or_uncaught_worker_error=repr(error),worker_started=started)),flush=True)
        return 1


if __name__=='__main__':sys.exit(bootstrap())
