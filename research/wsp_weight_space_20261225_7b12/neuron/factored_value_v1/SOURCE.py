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
PROTOCOL = json.loads('{"CVaR_alpha":"19/20","all_action_tree_nodes_per_root":[480,204,61],"alpha_reference_heads":[{"bytes":31281,"sha256":"2670a3938d155b676721a70e4ef8d410af0ef1a94d2e4ad2052a2896011dac81"},{"bytes":27149,"sha256":"98001c9a71d3682f41e7a0a0371639d618f12240f43d19fe6ee99fd8499a6296"},{"bytes":32360,"sha256":"3a0d39ebb6a99e52e1ac66d9fa2de19183c7045d7a7a523fe975245c29fc853c"}],"alpha_reference_protocol":{"bytes":3662,"sha256":"f9a127179ddd50f4e5c4c74791d77b052fd75c033db6a73deca7628fc515769d"},"alpha_reference_result":{"bytes":7070,"sha256":"5a8df3ac62a192464d88b9af526fc9f0f3cbfa5a5612660f66bedc4f80ef6c8b"},"artifacts":["SUMMARY.json","RESULT.json","PROGRAM.private.json","PARAMETERS.q48le","REFERENCE_VALUES.private.json"],"belief_indices":[0,32,33,34],"canonical_fee_keys":{"bytes":17424,"sha256":"8da638971815c84cc05ea390c8d7b18688255a453a710d15f13143acf800bdfe"},"cost_per_inclusive_decision":"1/100","deadline_tick":6,"dimensions":33,"eta":"84307385024375687/72057594037927936","fixed_case_count":12,"full_depths":[6,5,4],"gamma":"1/4","graph_layout":"all reachable exact fee/control nodes; groups cover all primitive scalars; no input-selected pruning","input_archive":{"bytes":242283,"sha256":"e4e7117f3cb44a455181d3f02c4e60467f5de32e488937b492708872a440a630"},"input_files":17,"input_manifest":{"bytes":1861,"sha256":"a720ca39ef84d5c65139a2c376dfd1274dade54c39735ae75060023b771a4985"},"input_uncompressed_bytes":369968,"lambda_hinge":"5","limits":{"AS":2147483648,"CPU_hard":520,"CPU_soft":500,"Fraction_bits":65536,"all_science_artifacts":20971520,"collect_total":67108864,"control_nodes":512,"emission_groups":24,"factored_query_dispatches":12000,"official_attestations":131072,"per_file":4194304,"primitive_scalars":58015,"wall":540},"model":{"bytes":172222,"sha256":"da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"},"no_new_E6_Actor_calls":true,"no_new_confirm256_or_external512_reads":true,"no_new_flattened_alpha":true,"no_new_worlds":true,"no_training_gradients":true,"output_regime":"complete artifacts required; partial cases retained but cannot qualify full task","parameter_layout":"16byte HPTFCQ48/u32 scalarcount/u32 scale48; little-endian i64 lower/upper per scalar","reference_law":"exact row-normalized F64 checkpoint transitions/confusion; new arithmetic reference","request_id":"wsp25-7b12-factored33-full-horizon-v1","roots":[{"fee":"0","label":"initial","state":0},{"fee":"4548635623644201/36028797018963968","label":"pending","state":1},{"fee":"2386907802506363/18014398509481984","label":"broken","state":5}],"schema":"hepta-factored-full-horizon-contract-v1","scope":"same first old world; fixed-eta new factorized architecture; no full177 quality claim","source_files":{"CONTRACT.zh.md":{"bytes":3783,"sha256":"32acf10908c97d8aa90d332a62821e02095f46d6e9afec473dd96fa0e0246777"},"circuit.py":{"bytes":8407,"sha256":"28293f51e5cf1cfd11435ce30029183e7233923e14165e6ed8ddd03f5863abd8"},"driver.py":{"bytes":15171,"sha256":"7f18f80edbef766d47d735a825476d39bcbbe67843ab46e203523b8a733d65f9"},"freeze.py":{"bytes":6099,"sha256":"48c8e0537b9c79d26a8b520a303da0c28d9427377b02f35cda7a723091ff1274"},"launcher.py.in":{"bytes":2637,"sha256":"0b083fb1d45b1f85d4689343ec1f106b804eaaf8312b81fbc4c87f7f30a6b6f3"},"qualify.py":{"bytes":5244,"sha256":"c048ab77526a7089569d211f69e903d25e84dfdc5deecd93c4ffa6a1b08955b8"}},"static_structure":{"bytes":1357,"sha256":"800457dc8295a08970872c1de0491da1c0dd5ea24f5b953be2d7dc8fafb45a24"},"status_at_freeze":"implementation synthetic qualification complete; zero real full-horizon circuit executions","synthetic_protocol":{"bytes":749,"sha256":"dce1292f8a0864448a06a57220fc3d153c4414b61ecfdc28e57657aec9d5b9cc"},"synthetic_qualification":{"bytes":935,"sha256":"6c16d44d695278e8562c5dd844caec50b5f7d71907c928a0ce702fec9395a1f2"},"theory":{"bytes":7233,"sha256":"113f6ec4cb5064682e0f6a108c166e245c3b8d2355afe3845aa01310be441b5f"},"world":{"bytes":9385,"sha256":"9fb615df35aefefc6bee1c24ea99f0a823695eb2e123b5fd308f682c26e35260"}}\n')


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
