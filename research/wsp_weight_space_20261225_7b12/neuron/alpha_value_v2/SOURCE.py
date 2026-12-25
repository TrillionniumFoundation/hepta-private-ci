"""Frozen private-input alpha compiler launcher; no dependency installation."""
import os
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[name]='1'
import gzip
import hashlib
import io
import json
import sys
import struct
import zipfile
from pathlib import Path
PROTOCOL = json.loads('{"artifacts":["SUMMARY.json","RESULT.json","HEAD_ROOT0.private.json","HEAD_ROOT1.private.json","HEAD_ROOT2.private.json","ROOT0_PART0.q48le","ROOT0_PART1.q48le","ROOT0_PART2.q48le","ROOT1_PART0.q48le","ROOT1_PART1.q48le","ROOT1_PART2.q48le","ROOT2_PART0.q48le","ROOT2_PART1.q48le","ROOT2_PART2.q48le"],"coefficient_export":{"all_scientific_artifacts_maximum_bytes":43778192,"compression":"none; bounds before and after storage are identical","empty_parts":"required valid16byte count0 header","exact_stream":"canonical normalized Fraction binary, ordered nodes/actions/vectors; SHA and widths retained","metadata_maximum_bytes":3145728,"missing_or_bad_part":"reject entire root; no partial-vector acceptance","part_header_bytes":16,"part_maximum_bytes":3115216,"part_rows":5900,"parts_per_root":3,"rounding":"exact floor/ceil with per-coefficient Fraction enclosure checks","scale":281474976710656,"vector_bytes":528},"coefficients":"exact Fraction, no gradient or belief-selected fitting","cost_per_inclusive_decision":"1/100","depth":2,"dimensions":33,"eta":"84307385024375687/72057594037927936","export_qualification":{"bytes":1168,"sha256":"5577f3e98c6980b7e7c088826b49b16646a79d241e0d44e32efb2b5e90fe8c5e"},"first_world":{"bytes":9385,"file":"worlds/development_000.json.gz","sha256":"9fb615df35aefefc6bee1c24ea99f0a823695eb2e123b5fd308f682c26e35260"},"full_177_quality_or_global_NDU_claim":false,"input_archive":{"bytes":201411,"sha256":"af14e56b29c668ef3d1f5e9f00ad3b5588e349d33af05d1d485d740c4f5b8e4c"},"input_manifest":{"bytes":1160,"sha256":"bd67b60095c90ff79e9528c980227e08dd67ac91f29805afe7ee41d8a93a7bd9"},"lambda_hinge":"5","limits":{"AS":2147483648,"CPU_hard":260,"CPU_soft":240,"Fraction_bits":65536,"artifact":4194304,"nodes_per_root":4096,"vectors_per_node":4096,"vectors_per_root":16384,"wall":300},"model":{"bytes":172222,"sha256":"da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"},"no_new_256_reads":true,"no_new_worlds":true,"original_risk_contract":{"bytes":5311,"sha256":"d4614bd44dfef980d168f26dac99e2c5ce0b63cf0618ff9917ff99ce12e20cbe"},"predecessor_unexecuted":{"bytes":604,"sha256":"f2935e40cce250f1c88a9322c5806d28b0c94b7fc7991fc51418faa46c82da35"},"pruning":"only exact duplicate vectors within the same root action","reference_law":"exact row-normalized F64 checkpoint transitions/confusion; new arithmetic reference","request_id":"wsp25-7b12-alpha33-two-step-v2","roots":[{"label":"initial","state":0},{"label":"pending","state":1},{"label":"broken","state":5}],"schema":"hepta-alpha33-two-step-contract-v2","source_files":{"CONTRACT.zh.md":{"bytes":4494,"sha256":"52d9e65e5e22490eb0e9f4912c3a1ad69ea27bea3cd7c0209e1ae58745e51391"},"MATHEMATICS.zh.md":{"bytes":3960,"sha256":"11441b7e592b6fd3f2850bb64bae3c4da11ce1704e01b082fd3a19ef2f3ea92d"},"compiler.py":{"bytes":10143,"sha256":"5b9764b4855321f8900fd9d3d0888afd1c0eb89cbeb134396bcf382d3e50b789"},"freeze.py":{"bytes":7306,"sha256":"b23968bf39b31addb58a98ef10a4c88007df27ede52240b08ea1d8b476d991a1"},"launcher.py.in":{"bytes":2904,"sha256":"243cb76b70451c1b0f22500b06344df25d7a1721dd2459a54d6446b51354d20b"},"qualify_export.py":{"bytes":2887,"sha256":"b3c56b52d97a9787547725e6d4a6fdb0c53dd5acdcd11d80737849b5dce1bb41"},"quantize.py":{"bytes":7408,"sha256":"38585a3a2df18e1160c11de7ace355afde55c08c2d2e2a3ccbbefd3cdceaa28d"},"runner.py":{"bytes":10495,"sha256":"8b659fe89b7eb1f8abc2a87d1d3de6e19866f7de570fff421792a7874d7033f4"}},"source_method_is_new_architecture":true,"status_at_freeze":"no alpha compilation or Bayes qualification executed","target_tick":6,"tests_per_root":["33 simplex vertices","uniform","same reference posterior from original history"]}\n')


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def bootstrap():
    started = False
    try:
        source = Path('../inputs/ALPHA_INPUT.private.zip')
        assert not source.is_symlink() and source.stat().st_size<=4*1024**2
        raw = source.read_bytes()
        assert pin(raw) == PROTOCOL['input_archive']
        folder = Path('.alpha_stage');folder.mkdir(exist_ok=False)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            assert len(archive.infolist())<=16 and sum(x.file_size for x in archive.infolist())<=8*1024**2
            metadata = archive.read('MANIFEST.json')
            assert pin(metadata) == PROTOCOL['input_manifest']
            manifest = json.loads(metadata)['files']
            assert set(archive.namelist()) == set(manifest)|{'MANIFEST.json'}
            for name,expected in manifest.items():
                path = Path(name);assert not path.is_absolute() and '..' not in path.parts
                body = archive.read(name);assert pin(body)==expected and len(body)<=4*1024**2
                target = folder/path;target.parent.mkdir(parents=True,exist_ok=True)
                with target.open('xb') as stream:stream.write(body);stream.flush();os.fsync(stream.fileno())
        sys.path.insert(0,str((folder/'code').resolve()))
        import runner
        started = True
        return runner.main(PROTOCOL,folder)
    except BaseException as error:
        if not started:
            result = dict(schema='hepta-alpha33-bootstrap-failure-v2',completed=False,
                error=repr(error),actual_scientific_compilations=0,new_Actor_calls=0,new_gradients=0,new_worlds=0)
            for name in ('SUMMARY.json','RESULT.json'):
                with Path(name).open('xb') as stream:stream.write((json.dumps(result)+'\n').encode());stream.flush();os.fsync(stream.fileno())
            for index in range(3):
                with Path('HEAD_ROOT'+str(index)+'.private.json').open('xb') as stream:
                    stream.write(b'{"completed":false,"not_started":true}\n');stream.flush();os.fsync(stream.fileno())
                for part in range(3):
                    with Path('ROOT'+str(index)+'_PART'+str(part)+'.q48le').open('xb') as stream:
                        stream.write(struct.pack('<8sIHH',b'HPTA48V2',0,33,2));stream.flush();os.fsync(stream.fileno())
        print(json.dumps(dict(bootstrap_or_uncaught_worker_error=repr(error),worker_started=started)),flush=True)
        return 1


if __name__ == '__main__':sys.exit(bootstrap())
