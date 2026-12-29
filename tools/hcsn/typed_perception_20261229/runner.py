"""Offline runner for a new, isolated copy of the three pinned crates."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'typed_renewal_20261229'
DOC=HERE.parents[2]/'research/hcsn_typed_perception_20261229'


def need(ok,label):
    if not ok:
        raise ValueError(label)


def stage(snapshot,out,private):
    need(not out.exists(),'fresh directory')
    receipt=json.loads((DOC/'RUST.json').read_bytes())
    env=os.environ.copy()
    env.update(RUSTUP_TOOLCHAIN='1.96.0',RUSTUP_AUTO_INSTALL='0',CARGO_NET_OFFLINE='true',
        CARGO_BUILD_JOBS='1',CARGO_PROFILE_TEST_DEBUG='0',CARGO_INCREMENTAL='0',CARGO_TERM_COLOR='never',
        CARGO_TARGET_DIR=str(out/'target'),HCSN_PROJECTED_ROOT=str(private),RUST_TEST_THREADS='1')
    subprocess.run([sys.executable,'-IBS',str(SOURCE/'stage.py'),str(snapshot),str(out)],check=True,env=env)
    src=out/'hepta-neuron/src'
    for name in ('frozen17.rs','spoken_readout.rs'):
        with (src/name).open('xb') as f:
            f.write((HERE/name).read_bytes())
        subprocess.run(['rustfmt','--edition','2024',str(src/name)],cwd=out,env=env,check=True)
    with (src/'hcsn_event.rs').open('ab') as f:
        f.write(b'\n#[cfg(test)]\ninclude!("frozen17.rs");\n')
    with (src/'cell_hcsn_event_journal_tests.rs').open('ab') as f:
        f.write(b'\n#[path = "spoken_readout.rs"]\nmod readout;\n')
    for name,h in receipt['compiled_sources'].items():
        need(hashlib.sha256((src/name).read_bytes()).hexdigest()==h,'staged code')
    r=subprocess.run(receipt['command'],cwd=out,env=env,stdout=subprocess.PIPE)
    with (out/'run.txt').open('xb') as f:
        f.write(r.stdout)
    r.check_returncode()
    lines=r.stdout.decode().splitlines()
    rows=[line.split(',') for line in lines if line.startswith('HCSN,')]
    need(len(rows)==3 and sum(s.endswith(' ... ok') for s in lines)==378,'test count')
    for row,original in zip(rows,receipt['models'],strict=True):
        need(row[1:4]==[original['tag'],'1440','720'] and row[-1]==original['choices'],'model')
        print(','.join(row))


if __name__=='__main__':
    stage(*(Path(t).resolve() for t in sys.argv[1:]))
