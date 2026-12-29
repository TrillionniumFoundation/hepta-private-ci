"""Compile metadata-only probes once against the exact tested crate; no run."""
import json, os, re, subprocess, sys
from hashlib import sha256
from pathlib import Path


def probe(deps, scratch, program, rustc, env):
    [library] = sorted(deps.glob('libcodex_hepta_neuron-*.rlib'))
    scratch.mkdir(mode=0o700)
    rows = {}
    for kind, required in [('positive', None),('reject_unbound','E0308'),
                            ('reject_private_port','E0603'),('reject_reuse','E0382')]:
        argv = [rustc,'--edition=2024','--crate-type=lib','--emit=metadata','--color=never',
                '-L','dependency='+str(deps),'--extern','codex_hepta_neuron='+str(library),
                '--crate-name',kind,'-o',str(scratch/(kind+'.rmeta'))]
        if required:
            argv += ['--cfg',kind]
        result = subprocess.run(argv+[str(program)],cwd=scratch,env=env,
                                capture_output=True,timeout=20)
        codes = re.findall(r'^error\[(E\d+)\]:', result.stderr.decode(), re.M)
        if required is None:
            ok = result.returncode == 0 and not codes and not result.stderr
        else:
            ok = result.returncode != 0 and codes == [required]
        if not ok:
            raise ValueError((kind,result.returncode,codes))
        rows[kind] = {'exit':result.returncode,'codes':codes}
    return {'results':rows,'probe_sha256':sha256(program.read_bytes()).hexdigest(),
            'emitted_metadata_only':True}


if __name__ == '__main__':
    dep, scratch = [Path(p).resolve() for p in sys.argv[1:]]
    output = probe(dep,scratch,Path(__file__).resolve().with_name('type_probe.rs'),
                   os.environ.get('RUSTC','rustc'),os.environ.copy())
    print(json.dumps(output,indent=2,sort_keys=True))
