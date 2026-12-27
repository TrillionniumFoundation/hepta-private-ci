"""Once-only CPU entrypoint for the frozen fresh64 scientific protocol."""
from pathlib import Path
import argparse,datetime,gzip,hashlib,json,os,platform,shutil,subprocess,sys,tarfile,time,traceback
ROOT=Path(__file__).resolve().parent
REQUEST_ID="wsp77-fit53-fresh64-cpu-20261217-v1"
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):
    with Path(p).open("x") as f:json.dump(x,f,indent=2,sort_keys=True,allow_nan=False);f.flush();os.fsync(f.fileno())
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input-bundle",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--wall-seconds",type=int,default=1800)
    args=parser.parse_args()
    if args.wall_seconds not in (540,1800):raise ValueError("only frozen 540 or 1800 second transport budgets allowed")
    started=time.monotonic();deadline=started+args.wall_seconds-30
    output=args.output.resolve();output.mkdir(parents=True,exist_ok=False)
    input_manifest=json.loads((ROOT/"INPUT_MANIFEST.json").read_text())
    for name,pin in input_manifest["files"].items():
        p=ROOT/name
        if p.stat().st_size!=pin["bytes"] or sha(p)!=pin["sha256"]:raise ValueError("input identity mismatch "+name)
    protocol=json.loads((ROOT/"PROTOCOL_FROZEN.json").read_text())
    parent=Path(protocol["parent"]);parent.parent.mkdir(parents=True,exist_ok=True)
    private_input=ROOT/"private"/"fit_53_A.json.gz"
    if parent.exists():
        if sha(parent)!=protocol["parent_gzip_sha256"]:raise ValueError("different parent path already exists")
    else:
        with private_input.open("rb") as source,parent.open("xb") as dest:
            shutil.copyfileobj(source,dest);dest.flush();os.fsync(dest.fileno())
        parent.chmod(0o400)
    if (ROOT/"results").exists():raise ValueError("research output directory already exists; no rerun/redraw")
    (ROOT/"results").mkdir()
    env=os.environ.copy()
    for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):env[key]="1"
    env["CUDA_VISIBLE_DEVICES"]=""
    phases={};error=None
    start_receipt=dict(schema="fit53-cloud-start-v1",request_id=REQUEST_ID,utc=utc(),
        input_bundle_sha256=sha(args.input_bundle),input_manifest_sha256=sha(ROOT/"INPUT_MANIFEST.json"),
        protocol_sha256=sha(ROOT/"PROTOCOL_FROZEN.json"),source_sha256=sha(ROOT/"run_experiment.py"),
        device="CPU",device_basis="Scientific source calls NumPy/SciPy CPU arrays and BLAS only; CUDA hidden.",
        python=sys.version,platform=platform.platform(),scientific_wall_budget_seconds=args.wall_seconds-30,
        total_wall_budget_seconds=args.wall_seconds,no_prior_results=True,no_new_entropy_at_entry=True)
    save(output/"CLOUD_START.json",start_receipt)
    try:
        for phase in ("prepare","test"):
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError("fixed scientific budget exhausted")
            begin=time.monotonic()
            with (output/(phase+".stdout.log")).open("xb") as out,(output/(phase+".stderr.log")).open("xb") as err:
                p=subprocess.run([sys.executable,str(ROOT/"run_experiment.py"),phase],cwd=ROOT,env=env,
                    stdout=out,stderr=err,timeout=remaining,check=False)
            phases[phase]=dict(returncode=p.returncode,wall_seconds=time.monotonic()-begin,completed=p.returncode==0)
            if p.returncode:raise RuntimeError("scientific phase failed: "+phase+" returncode="+str(p.returncode))
    except BaseException as exc:
        error=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
        save(output/"FAILURE.json",error)
    archive=output/"full-results.tar.gz"
    include=[ROOT/"PROTOCOL_FROZEN.json",ROOT/"PROTOCOL_FREEZE_RECEIPT.json",
        ROOT/"INPUT_MANIFEST.json",ROOT/"run_experiment.py",ROOT/"cloud_run.py",ROOT/"RECOVERY_NOTICE.json"]
    for folder in ("results","static_diagnostics","vendor","original_sources"):
        include.extend(p for p in sorted((ROOT/folder).rglob("*")) if p.is_file() and "__pycache__" not in str(p))
    with archive.open("xb") as raw,gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as gz:
        with tarfile.open(mode="w",fileobj=gz) as tar:
            for p in include:
                info=tar.gettarinfo(str(p),arcname=str(p.relative_to(ROOT)))
                info.uid=info.gid=0;info.uname=info.gname="";info.mtime=0
                with p.open("rb") as stream:tar.addfile(info,stream)
    if archive.stat().st_size>32*1024*1024:raise ValueError("provider artifact cap exceeded: complete archive and original rows retained; no truncation or deletion; transport incomplete")
    complete=(ROOT/"results/TEST_RESULTS.json").exists() and error is None
    test=json.loads((ROOT/"results/TEST_RESULTS.json").read_text()) if complete else None
    frozen=ROOT/"results/CANDIDATES_FROZEN.json";freeze=json.loads(frozen.read_text()) if frozen.exists() else None
    result=dict(schema="fit53-cloud-result-v1",request_id=REQUEST_ID,complete=complete,phases=phases,error=error,
        source_input_pins=start_receipt,device="CPU",freeze_receipt_sha256=sha(frozen) if frozen.exists() else None,
        environment=freeze["environment"] if freeze else None,selected=freeze["selected"] if freeze else None,
        validation_gate=freeze["validation_gate"] if freeze else None,summary=test["aggregate"] if test else None,
        direct_minus_gradient=test["direct_minus_gradient"] if test else None,
        phase_cost=dict(prepare=freeze,test={k:test[k] for k in ("cost","exact_evaluator_cost","total_cpu_seconds","total_wall_seconds")} if test else None),
        total_wall_seconds=time.monotonic()-started,ndu_acceptance_claim=False,
        archive=dict(path="full-results.tar.gz",bytes=archive.stat().st_size,sha256=sha(archive)),
        parent_input_excluded_from_output_archive=True,parent_is_preserved_in_bound_private_input_bundle=True)
    save(output/"result.json",result)
    files=[dict(path=p.name,bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(output.iterdir()) if p.is_file()]
    save(output/"artifact-manifest.json",dict(schema="hepta-artifact-manifest-v1",request_id=REQUEST_ID,files=files))
    print(json.dumps(dict(request_id=REQUEST_ID,complete=complete,output=str(output),
        archive_bytes=archive.stat().st_size,archive_sha256=sha(archive))))
    if not complete:raise SystemExit(2)
if __name__=="__main__":main()
