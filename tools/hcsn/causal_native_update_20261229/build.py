"""Build the stand-alone offline driver against an exact, clean mainline codex-rs tree."""
from pathlib import Path
import argparse
import os, subprocess, hashlib, json, sys, time, shutil

TREE = "1019973e2a70002f959f5b36ee25a21479a66a21"


def tree(directory):
    entries = []
    count = 0
    for path in directory.iterdir():
        name = path.name.encode()
        if path.is_dir() and not path.is_symlink():
            mode = b"40000"
            oid, files = tree(path)
            count += files
        else:
            if path.is_symlink():
                mode, data = b"120000", os.readlink(path).encode()
            else:
                mode = b"100755" if path.stat().st_mode & 0o111 else b"100644"
                data = path.read_bytes()
            oid = hashlib.sha1(b"blob %d\0" % len(data) + data).digest()
            count += 1
        entries.append((name + (b"/" if mode == b"40000" else b""), mode + b" " + name + b"\0" + oid))
    body = b"".join(v for _, v in sorted(entries))
    return hashlib.sha1(b"tree %d\0" % len(body) + body).digest(), count


def require_tree(path):
    oid, count = tree(path)
    if oid.hex() != TREE or count != 10469:
        raise ValueError(("mainline mismatch", oid.hex(), count))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("work", type=Path, help="fresh scratch with exactly the codex-rs subtree")
    ap.add_argument("tool", type=Path, help="bin directory for Rust 1.96.0")
    opts = ap.parse_args()
    A = opts.work.resolve(strict=True)
    C = A / "codex-rs"
    tool = opts.tool.resolve(strict=True)
    require_tree(C)
    if set(p.name for p in A.iterdir()) != {"codex-rs"}:
        raise ValueError("require fresh work directory")
    src = A / "src"
    src.mkdir()
    for name in ("update.rs", "dense.rs", "record.rs", "role.rs", "proposal.rs"):
        shutil.copyfile(Path(__file__).with_name(name), src/name)
    target=A/'target'
    env=os.environ.copy()
    env.update(PATH=str(tool)+os.pathsep+env['PATH'],CARGO_NET_OFFLINE='true',CARGO_TARGET_DIR=str(target),CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0',RUSTC=str(tool/'rustc'),RUSTDOC=str(tool/'rustdoc'),CARGO_BUILD_JOBS='3',CARGO_PROFILE_DEV_OPT_LEVEL='2')
    args=['build','--offline','--locked','-p','codex-hepta-neuron','-p','codex-hepta-learning-artifacts','--lib','--message-format=json-render-diagnostics']
    cargo=tool/'cargo'
    v=subprocess.check_output([str(cargo),'--version'],env=env,cwd=C,text=True).strip()
    rv=subprocess.check_output([env['RUSTC'],'--version'],env=env,cwd=C,text=True).strip()
    if not (v.startswith('cargo 1.96.0 ') and rv.startswith('rustc 1.96.0 ')):raise ValueError('toolchain')
    print('disk',shutil.disk_usage(A).free,flush=True)
    start=time.monotonic()
    with (A/'lib.stderr').open('wb') as err,(A/'lib.jsonl').open('wb') as out:
     status=subprocess.run([str(cargo)]+args,env=env,cwd=C,stdout=out,stderr=err).returncode
    errors=(A/'lib.stderr').read_bytes()
    if status!=0:
     print(errors.decode(errors='replace')[-1200:].replace(str(Path.home()),'~'))
     sys.exit(1)
    items=[json.loads(s) for s in (A/'lib.jsonl').read_bytes().splitlines()]
    deps={}
    for n in ['codex_hepta_types','codex_hepta_infer_core','codex_hepta_neuron','codex_hepta_learning_artifacts','serde_json']:
     files=[f for r in items if r.get('reason')=='compiler-artifact' and r['target']['name']==n for f in r.get('filenames',[]) if f.endswith('.rlib')]
     print(n,[Path(f).name for f in files])
     deps[n]=files[-1]
    (A/'deps.json').write_text(json.dumps(deps))
    info=dict(cargo=v,rustc=rv,build_args=args,elapsed=time.monotonic()-start,status=status,jobs=3,debug=0,incremental=False,opt=2,diagnostic_sha256=hashlib.sha256(errors).hexdigest())
    (A/'lib.json').write_text(json.dumps(info))
    print(info)
    deps=json.loads((A/'deps.json').read_bytes())
    args=[str(tool/'rustc'),'--edition','2024','-C','opt-level=3','-L','dependency='+str(A/'target/debug/deps')]
    for name,p in sorted(deps.items()):args.extend(['--extern',f'{name}={p}'])
    args+=['src/update.rs','-o','update']
    start=time.monotonic()
    p=subprocess.run(args,cwd=A,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    print(p.stderr.decode()[-3100:].replace(str(Path.home()),'~'))
    if p.returncode: sys.exit(1)
    info=dict(seconds=time.monotonic()-start,compiler_stderr_sha256=hashlib.sha256(p.stderr).hexdigest(),binary_sha256=hashlib.sha256((A/'update').read_bytes()).hexdigest(),source={s.name:hashlib.sha256(s.read_bytes()).hexdigest() for s in sorted((A/'src').glob('*.rs'))})
    (A/'update.json').write_text(json.dumps(info))
    print(info)
    require_tree(C)
    tmp=A/'tmp';tmp.mkdir(exist_ok=True)
    env['TMPDIR']=str(tmp)
    args=['test','--offline','--locked','-p','codex-hepta-neuron','--lib','mixed::update::','--','--test-threads=1']
    start=time.monotonic()
    with (A/'tests.stdout').open('wb') as out,(A/'tests.stderr').open('wb') as err:
     p=subprocess.run([str(tool/'cargo')]+args,cwd=C,env=env,stdout=out,stderr=err,timeout=720)
    stdout=(A/'tests.stdout').read_bytes();stderr=(A/'tests.stderr').read_bytes()
    print(stdout.decode()[-1400:].replace(str(Path.home()),'~'))
    if p.returncode or b"5 passed; 0 failed" not in stdout:
     print(stderr.decode()[-900:].replace(str(Path.home()),'~'));sys.exit(1)
    data=dict(args=args,status=p.returncode,seconds=time.monotonic()-start,summary=stdout.decode().strip().splitlines(),compiler_stderr_sha256=hashlib.sha256(stderr).hexdigest())
    (A/'tests.json').write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
    require_tree(C)
