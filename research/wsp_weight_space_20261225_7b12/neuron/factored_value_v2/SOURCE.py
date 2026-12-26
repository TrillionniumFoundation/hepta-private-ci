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
PROTOCOL = json.loads('{"CVaR_alpha":"19/20","accounting_revision":{"bytes":1155,"sha256":"3a3763059fd1bbfa8b2632a69f11de29a98bc4436c13c605867df4f11e429a0b"},"all_action_tree_nodes_per_root":[480,204,61],"alpha_reference_heads":[{"bytes":31281,"sha256":"2670a3938d155b676721a70e4ef8d410af0ef1a94d2e4ad2052a2896011dac81"},{"bytes":27149,"sha256":"98001c9a71d3682f41e7a0a0371639d618f12240f43d19fe6ee99fd8499a6296"},{"bytes":32360,"sha256":"3a0d39ebb6a99e52e1ac66d9fa2de19183c7045d7a7a523fe975245c29fc853c"}],"alpha_reference_protocol":{"bytes":3662,"sha256":"f9a127179ddd50f4e5c4c74791d77b052fd75c033db6a73deca7628fc515769d"},"alpha_reference_result":{"bytes":7070,"sha256":"5a8df3ac62a192464d88b9af526fc9f0f3cbfa5a5612660f66bedc4f80ef6c8b"},"artifacts":["SUMMARY.json","RESULT.json","PROGRAM.private.json","PARAMETERS.q48le","REFERENCE_VALUES.private.json"],"belief_indices":[0,32,33,34],"canonical_fee_keys":{"bytes":17424,"sha256":"8da638971815c84cc05ea390c8d7b18688255a453a710d15f13143acf800bdfe"},"cost_per_inclusive_decision":"1/100","deadline_tick":6,"dimensions":33,"environment_revision":2,"eta":"84307385024375687/72057594037927936","fixed_case_count":12,"full_depths":[6,5,4],"gamma":"1/4","graph_layout":"all reachable exact fee/control nodes; groups cover all primitive scalars; no input-selected pruning","input_archive":{"bytes":242281,"sha256":"b1e7692ecfffd8cbe17d708e58af2167e10cc92249fdc7d8170c35814a783f9e"},"input_files":17,"input_manifest":{"bytes":1861,"sha256":"7a6128384c96ef8ae1029149b2d060ffd346ce04206ff5105009556b3be4eac8"},"input_uncompressed_bytes":369979,"lambda_hinge":"5","limits":{"AS":2147483648,"CPU_hard":520,"CPU_soft":500,"Fraction_bits":65536,"all_science_artifacts":20971520,"collect_total":67108864,"control_nodes":512,"emission_groups":24,"factored_query_dispatches":12000,"official_attestations":131072,"per_file":4194304,"primitive_scalars":58015,"wall":540},"model":{"bytes":172222,"sha256":"da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"},"no_new_E6_Actor_calls":true,"no_new_confirm256_or_external512_reads":true,"no_new_flattened_alpha":true,"no_new_worlds":true,"no_training_gradients":true,"output_regime":"complete artifacts required; partial cases retained but cannot qualify full task","parameter_layout":"16byte HPTFCQ48/u32 scalarcount/u32 scale48; little-endian i64 lower/upper per scalar","predecessor_unexecuted":{"bytes":701,"sha256":"ebe2920c3e2c0367718f2128603236533acac2d97ae71492bd2b6c034238afb8"},"reference_law":"exact row-normalized F64 checkpoint transitions/confusion; new arithmetic reference","request_id":"wsp25-7b12-factored33-full-horizon-v2","roots":[{"fee":"0","label":"initial","state":0},{"fee":"4548635623644201/36028797018963968","label":"pending","state":1},{"fee":"2386907802506363/18014398509481984","label":"broken","state":5}],"schema":"hepta-factored-full-horizon-contract-v2","scope":"same first old world; fixed-eta new factorized architecture; no full177 quality claim","source_files":{"CONTRACT.zh.md":{"bytes":4148,"sha256":"282778fe598216f27a17d4e01588dfbbb3b8482f5282a46981b89ecadf7fdc98"},"circuit.py":{"bytes":8407,"sha256":"28293f51e5cf1cfd11435ce30029183e7233923e14165e6ed8ddd03f5863abd8"},"driver.py":{"bytes":15182,"sha256":"f3e8ae3a6c8e87e963d6c09ea1c240d488d65f195711e2be77cf6be95eb085b2"},"freeze.py":{"bytes":6327,"sha256":"7f5fad4eed237b5a4d14e17246990bb4606937cbd0be79ebe9daf09c6ff95a9c"},"launcher.py.in":{"bytes":2637,"sha256":"0b083fb1d45b1f85d4689343ec1f106b804eaaf8312b81fbc4c87f7f30a6b6f3"},"qualify.py":{"bytes":5244,"sha256":"c048ab77526a7089569d211f69e903d25e84dfdc5deecd93c4ffa6a1b08955b8"},"qualify_accounting.py":{"bytes":4252,"sha256":"3fca28f2ac4740028157b3096d383d5890dae7e05f64231b42daf28f60898945"}},"static_structure":{"bytes":1357,"sha256":"800457dc8295a08970872c1de0491da1c0dd5ea24f5b953be2d7dc8fafb45a24"},"status_at_freeze":"implementation synthetic qualification complete; zero real full-horizon circuit executions","synthetic_protocol":{"bytes":714,"sha256":"1bd30a1c0c94e14d966bfa6420025d8332099550871778f5d16cd5060f3e8f3c"},"synthetic_qualification":{"bytes":1383,"sha256":"100e71143d885ae7c9f0658021558878633f6a862b49523955ae2e608c6d1cd5"},"theory":{"bytes":7233,"sha256":"113f6ec4cb5064682e0f6a108c166e245c3b8d2355afe3845aa01310be441b5f"},"world":{"bytes":9385,"sha256":"9fb615df35aefefc6bee1c24ea99f0a823695eb2e123b5fd308f682c26e35260"}}\n')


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
