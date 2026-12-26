"""Stage unchanged upstream sources in a new directory. No automatic builds or downloads."""
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tomllib

TREE='0cf15ef38da5904b6c2c99cb7488fc75324a4201'
HERE=Path(__file__).resolve().parent
NAME='study-session-owner'
SOURCES=("Cargo.toml","lib.rs","owner.rs","replay.rs")
LOCK_ID="7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a"
PINS={
    "app-server/src/external_agent_migration/session_observation.rs":
        "27db885d615d75b63cbb1fe33bb385be729d583b64bd24d1e8935f5ffddf7c76",
    "external-agent-migration/src/sessions/mod.rs":
        "90ceed3488df57a6533ca180ea71bd1b7e7dcbda500fedf109151a17fd5ecf06",
    "external-agent-migration/src/sessions/observed_source.rs":
        "83a453fa96890d232a6415001195b629fd8585264a475bfb618a116faf53ca1d",
    "external-agent-migration/src/sessions/records_cla.rs":
        "c45bb8e254543d3d18994aeb5428013e68f0eb7be41fa7d17dc713fc2cbf49f7",
    "external-agent-migration/src/sessions/records_common.rs":
        "55bd45b09192ce1da6f81210519b0d2248d8a7a601a45ef9c6aa467090cdd272",
    "hepta-neuron/src/head_learning_contract.rs":
        "2b10e80da3b26b8acf289000f3717c326a3d6e6e3f3673fe857c22399d8eb7c9",
}


def originals(directory):
    root=directory/'codex-rs'
    if sha256((directory/'prior.lock').read_bytes()).hexdigest()!=LOCK_ID:
        raise ValueError('unexpected original lock')
    for name,expected in PINS.items():
        if sha256((root/name).read_bytes()).hexdigest()!=expected:
            raise ValueError('unexpected upstream source')
    for name in SOURCES:
        if (root/NAME/name).read_bytes()!=(HERE/name).read_bytes():
            raise ValueError('study copy differs')


def stage(repository,destination):
    git=['git','--no-lazy-fetch','-C',str(repository)]
    commit=subprocess.check_output(git+['rev-parse','HEAD']).decode().strip()
    tree=subprocess.check_output(git+['rev-parse',commit+':codex-rs']).decode().strip()
    if tree!=TREE:
        raise ValueError('wrong codex-rs tree')
    destination.mkdir(mode=0o700,exist_ok=False)
    with subprocess.Popen(git+['archive','--prefix=codex-rs/',tree],stdout=subprocess.PIPE) as export:
        with tarfile.open(fileobj=export.stdout,mode='r|') as archive:
            archive.extractall(destination,filter='data')
        if export.wait():
            raise ValueError('export failed')
    root=destination/'codex-rs'
    manifest=root/'Cargo.toml'
    before=manifest.read_text()
    marker='[workspace]\nmembers = [\n'
    if before.count(marker)!=1:
        raise ValueError('workspace changed')
    manifest.write_text(before.replace(marker,marker+f'    "{NAME}",\n'))
    shutil.copyfile(root/'Cargo.lock',destination/'prior.lock')
    pkg=root/NAME
    pkg.mkdir()
    for name in SOURCES:
        shutil.copyfile(HERE/name,pkg/name)
    originals(destination)


def check(directory):
    originals(directory)
    def inventory(file):
        return {(a['name'],a['version'],a.get('source')):a for a in tomllib.loads(file.read_text())['package']}
    old=inventory(directory/'prior.lock')
    new=inventory(directory/'codex-rs'/'Cargo.lock')
    difference=new.keys()-old.keys()
    if len(difference)!=1 or next(iter(difference))[0]!=NAME or any(new.get(k)!=v for k,v in old.items()):
        raise ValueError('unexpected dependency change')


if __name__=='__main__':
    if sys.argv[1]=='--check':
        check(Path(sys.argv[2]))
    else:
        stage(Path(sys.argv[1]),Path(sys.argv[2]))
