"""Run offline suites in separate processes to keep their local imports independent."""
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from platform import python_version
from importlib.metadata import version
ROOT=Path(__file__).resolve().parent
GROUPS=("choice","drift","generation","human","joint","joint/dynamic")


def run(name):
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",OMP_NUM_THREADS="1")
    r=subprocess.run([sys.executable,"-B","-m","unittest","discover","-v"],cwd=ROOT/name,env=env,
                     capture_output=True,text=True)
    if r.returncode:
        print(r.stderr,file=sys.stderr)
        raise RuntimeError(name)
    total=int(re.search(r"Ran (\d+) tests?",r.stderr).group(1))
    skipped=[line for line in r.stderr.splitlines() if " ... skipped " in line]
    return name,dict(total=total,passed=total-len(skipped),skipped=skipped)


def links():
    paths=list(ROOT.rglob("*.md"))
    refs=[]
    for p in paths:
        for key in re.findall(r"\]\(([^\)\s]+)\)",p.read_text()):
            if key.startswith(("https:","http:","#")):
                continue
            target=(p.parent/key.split("#")[0]).resolve()
            if not target.exists():
                raise FileNotFoundError(str(p.relative_to(ROOT))+" -> "+key)
            refs.append(key)
    return dict(documents=len(paths),local_links=len(refs))


def verify():
    with ThreadPoolExecutor(3) as workers:
        data=dict(workers.map(run,GROUPS))
    sources={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()
             for f in sorted(ROOT.rglob("*")) if f.suffix in (".py",".rs",".hia")}
    return dict(python=python_version(),versions={k:version(k) for k in ("numpy","scipy","Pillow")},
            suites=data,passed=sum(q["passed"] for q in data.values()),total=sum(q["total"] for q in data.values()),
            tracked_sources=len(sources),source_digest=hashlib.sha256(json.dumps(sources,sort_keys=True).encode()).hexdigest(),
            docs=links())


if __name__=="__main__":
    print(json.dumps(verify(),indent=2,ensure_ascii=False))
