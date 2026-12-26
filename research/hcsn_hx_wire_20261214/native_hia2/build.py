"""Rebuild both HIA programs with the audited Hepta compiler on Linux x86-64."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from .generate import ROOT
from .loop import training_program

HEPTA_COMMIT = 'dafd797f12c3175241d5977166a243db51b2cea7'


def compile_all(folder):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import emit_program_machine,compile_program_machine
    receipts = {}
    for name,src in [('hx2',(ROOT/'hx2.hia').read_bytes()), ('loop',training_program().encode()),
                     ('unscaled',training_program(1).encode())]:
        target=folder/(name+'.so')
        start=perf_counter()
        prog=assemble_program(src)
        image=emit_program_machine(prog)
        report=compile_program_machine(image,program=prog,output=target,kind='shared',linker='ld')
        elapsed=perf_counter()-start
        keys=('schema','profile','target','kind','core_sha256','implementation_sha256',
              'machine_text_sha256','object_sha256','artifact_sha256','artifact_bytes',
              'machine_text_bytes','exports','claims')
        receipt={k:report[k] for k in keys}
        if receipt['artifact_sha256']!=sha256(target.read_bytes()).hexdigest():
            raise ValueError('machine image changed since link')
        receipt.update(assembly_sha256=sha256(src).hexdigest(),assembly_bytes=len(src),
                       compile_seconds=elapsed)
        print(name,receipt['artifact_sha256'],receipt['artifact_bytes'],elapsed)
        receipts[name]=receipt
    return receipts


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    parser.add_argument('--record',type=Path)
    cfg=parser.parse_args()
    cfg.directory.mkdir(parents=True,exist_ok=False)
    actual=compile_all(cfg.directory.resolve())
    if cfg.record:
        cfg.record.write_text(json.dumps(actual,indent=2)+'\n')
    else:
        expected=json.loads((ROOT/'build.json').read_text())
        for name in actual:
            for field in ('assembly_sha256','core_sha256','machine_text_sha256','object_sha256','artifact_sha256'):
                if actual[name][field]!=expected[name][field]:
                    raise ValueError('Rebuild hash mismatch: '+name+' '+field)
