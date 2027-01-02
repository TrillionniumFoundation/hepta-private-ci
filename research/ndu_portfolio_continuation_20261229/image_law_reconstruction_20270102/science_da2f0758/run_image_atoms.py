"""One new-environment image-only observation; fixed inputs and no fitted choices."""
import argparse
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import zipfile

from image_atom_math import analyze, fresh_work


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def decode(raw):
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def finite(text):
        value = float(text)
        if not math.isfinite(value):
            raise ValueError("nonfinite JSON float")
        return value
    def reject(_):
        raise ValueError("nonfinite JSON constant")
    return json.loads(raw, object_pairs_hook=unique, parse_float=finite, parse_constant=reject)


def read_exact(path, expected, work, counter):
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("regular input/source path")
    st = path.stat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
            or not 0 < expected["bytes"] <= 4*1024**2 or st.st_size != expected["bytes"]):
        raise ValueError("bounded exact regular file")
    with path.open("rb") as stream:
        raw = stream.read(expected["bytes"]+1)
    work[counter] += len(raw)
    after = path.stat()
    if (identity(raw) != {k:expected[k] for k in ("bytes", "sha256")}
            or any(getattr(st,k) != getattr(after,k)
                   for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"))):
        raise ValueError("exact file identity changed")
    return raw


def write(path, raw):
    if len(raw) > 4*1024**2:
        raise ValueError("four MiB individual artifact ceiling")
    fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd,"wb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def document(path, value):
    write(path, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode())


def process_status():
    fields = {}
    for line in Path("/proc/self/status").read_text().splitlines():
        key, _, value = line.partition(":")
        if key in ("VmRSS", "VmSize", "VmPeak", "Threads", "CapEff", "NoNewPrivs"):
            fields[key] = value.strip()
    return fields


def source_audit(repo, freeze, work):
    observed, seen = {}, set()
    for row in freeze["files"]:
        rel = Path(row["path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel) in seen:
            raise ValueError("canonical unique source path")
        seen.add(str(rel))
        observed[str(rel)] = identity(read_exact(repo/rel, row, work, "source_bytes_read"))
    if len(seen) != freeze["file_count"] or sum(x["bytes"] for x in observed.values()) != freeze["total_bytes"]:
        raise ValueError("complete frozen source roster")
    paths=list(repo.rglob("*"))
    if any(p.is_symlink() for p in paths) or {p.relative_to(repo).as_posix() for p in paths if p.is_file()}!=seen|{"SOURCE_FREEZE.json"}:
        raise ValueError("exact source namespace")
    return observed


def environment(binding, work):
    if sys.platform != "linux" or sys.byteorder != "little":
        raise ValueError("little-endian Linux required")
    if sys.version != binding["environment"]["python_full"]:
        raise ValueError("observed Python identity changed")
    inherited = {key:list(resource.getrlimit(getattr(resource,"RLIMIT_"+key)))
                 for key in ("AS","CPU","FSIZE","NOFILE","CORE","DATA","NPROC")}
    required = dict(AS=[16*1024**3]*2, CPU=[550,560], FSIZE=[4*1024**2]*2, NOFILE=[64,64], CORE=[0,0])
    if any(inherited[k] != v for k,v in required.items()) or len(os.sched_getaffinity(0)) != 1:
        raise ValueError("actual inherited CPU600 process contract")
    resource.setrlimit(resource.RLIMIT_CPU, (120,125))
    for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS",
                "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    sys.dont_write_bytecode = True
    import torch
    import numpy as np
    if (str(torch.__version__) != binding["environment"]["torch"]
            or np.__version__ != binding["environment"]["numpy"] or torch.cuda.is_initialized()):
        raise ValueError("observed CPU library tuple changed")
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    if torch.get_num_threads()!=1 or torch.get_num_interop_threads()!=1:
        raise ValueError("one-thread Torch execution")
    records = {}
    for name, expected in binding["environment"]["distribution_records"].items():
        distribution = importlib.metadata.distribution(name)
        entries = [p for p in distribution.files or ()
                   if len(p.parts)==2 and str(p).endswith(".dist-info/RECORD")]
        if len(entries)!=1 or distribution.version!=expected["version"]:
            raise ValueError("one top-level observed distribution RECORD")
        path = distribution.locate_file(entries[0])
        if path.stat().st_size > 4*1024**2:
            raise ValueError("bounded distribution RECORD")
        raw = path.read_bytes(); work["package_record_bytes_read"] += len(raw)
        records[name] = dict(version=distribution.version, record_sha256=hashlib.sha256(raw).hexdigest())
    if records != binding["environment"]["distribution_records"]:
        raise ValueError("observed eleven RECORD identities changed")
    if torch.__config__.show() != binding["environment"]["torch_configuration"]:
        raise ValueError("observed Torch build/CPU configuration changed")
    return torch, np, dict(python=sys.version, torch=str(torch.__version__), numpy=np.__version__,
        distribution_records=records, inherited_rlimits=inherited,
        actual_cpu_limit=list(resource.getrlimit(resource.RLIMIT_CPU)),
        affinity=sorted(os.sched_getaffinity(0)), uid=os.getuid(), euid=os.geteuid(),
        process_status=process_status(), gpu_initialized=torch.cuda.is_initialized(),
        cgroup_enforced=False, aggregate_memory_hard_limit_claimed=False,
        nonprivileged_NPROC_qualification_claimed=False,
        environment_identity_scope="Version strings, top-level RECORD bytes and Torch config; not all installed file bytes.")


def parameter_identity(model, torch):
    result = {}
    for name, tensor in sorted(model.state_dict().items()):
        if tensor.device.type!="cpu" or tensor.dtype!=torch.float64:
            raise ValueError("original FP64 CPU model parameters")
        raw = tensor.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
        result["image."+name] = dict(shape=list(tensor.shape), dtype=str(tensor.dtype),
                                    device=str(tensor.device), sha256=hashlib.sha256(raw).hexdigest())
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True); parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--inputs", required=True); parser.add_argument("--output", required=True)
    args = parser.parse_args()
    repo, inputs, output = map(lambda p:Path(p).absolute(), (args.repo,args.inputs,args.output))
    if repo.resolve()!=Path(__file__).resolve().parent or not output.is_dir() or output.is_symlink():
        raise ValueError("fixed scientific source root and owned output directory")
    os.umask(0o077); started=time.monotonic()
    def alarm(_s,_f): raise TimeoutError("120-second Python scientific alarm")
    signal.signal(signal.SIGALRM,alarm); signal.alarm(120)
    write(output/"RUN_ONCE.marker", (args.freeze_sha256+"\n").encode())
    document(output/"RUN_STARTED.json",dict(schema="hepta.image-law-start.v1",
        source_freeze_sha256=args.freeze_sha256,python=sys.version,model_forwards=0,
        request_id="ndu-image-law-reconstruction-288d085a-20270102-v1"))
    private=output/"private"; private.mkdir(mode=0o700)
    work=dict(source_bytes_read=0, input_bytes_read=0, package_record_bytes_read=0,
        model_constructions_attempted=0, model_constructions_completed=0,
        model_batches_attempted=0, model_batches_completed=0, model_rows_completed=0,
        dense_macs_charged=0, torch_pixel_terms_attempted=0, torch_pixel_terms_completed=0,
        numpy_pixel_terms_attempted=0, numpy_pixel_terms_completed=0,
        numpy_atom_subtractions_completed=0, backward_calls=0, fit_calls=0, ndu_roots=0,
        speech_model_calls=0, validation_test_tensor_reads=0, parameter_updates=0,
        normalized_pixel_values=0, saved_array_words=0, residual_word_comparisons=0,
        square_word_comparisons=0, loss_word_comparisons=0)
    integer_work=fresh_work(); files={}; result=dict(schema="hepta.image-law-reconstruction-result.v1",
        success=False, phase="source", production_activation_authorized=False,
        historical_e470_memory_recovered=False, cross_environment_forward_identity_claimed=False,
        source_freeze_sha256=args.freeze_sha256, request_id="ndu-image-law-reconstruction-288d085a-20270102-v1",
        work_counting_scope="Named algorithm operations and explicit audit-read bytes; interpreter/native-loader I/O and Fraction internals are measured by whole-run resource usage, not counted as instructions.",
        post_operation_counters_are_completed_lower_bounds_on_failure=True,
        unrecorded_inflight_work_assumed_zero=False)
    write(output/"EVENTS.jsonl",b""); sequence=0; binding=None; model=None; freeze=None
    def event(kind,detail):
        nonlocal sequence
        if sequence>=96:raise ValueError("bounded event count")
        raw=(json.dumps(dict(sequence=sequence,kind=kind,elapsed_seconds=time.monotonic()-started,
                            detail=detail),sort_keys=True,allow_nan=False)+"\n").encode()
        if len(raw)>16384:raise ValueError("bounded event size")
        with (output/"EVENTS.jsonl").open("ab") as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        sequence+=1
    def guard():
        if time.monotonic()-started>120:raise TimeoutError("scientific wall guard")
    def save_array(name,array,np):
        if array.dtype!=np.float64 or not np.isfinite(array).all():
            raise ValueError("finite FP64 artifact")
        p=private/name
        with p.open("xb") as stream:
            np.save(stream,np.ascontiguousarray(array),allow_pickle=False);stream.flush();os.fsync(stream.fileno())
        raw=p.read_bytes()
        if len(raw)>4*1024**2:raise ValueError("bounded NPY")
        files[name]=dict(identity(raw),shape=list(array.shape),dtype="<f8")
        work["saved_array_words"]+=array.size
    try:
        freeze_raw=(repo/"SOURCE_FREEZE.json").read_bytes()
        if hashlib.sha256(freeze_raw).hexdigest()!=args.freeze_sha256:raise ValueError("external source freeze")
        freeze=decode(freeze_raw)
        if freeze["schema"]!="hepta.image-law-reconstruction-source.v1":raise ValueError("source schema")
        result["sources_before"]=source_audit(repo,freeze,work)
        binding=decode((repo/"BINDINGS.json").read_bytes())
        if set(p.name for p in inputs.iterdir())!={r["name"] for r in binding["input_pins"]}:
            raise ValueError("exact four original inputs")
        raw={r["name"]:read_exact(inputs/r["name"],r,work,"input_bytes_read") for r in binding["input_pins"]}
        result["inputs_before"]={k:identity(v) for k,v in raw.items()}
        manifest=decode(raw["INPUT_MANIFEST.json"]); selected=manifest["image"]["split_records"]["train"]
        if (manifest["schema"]!="hepta.global-ndu-development64-inputs.v1"
            or selected["source_rows"]!=list(range(64)) or selected["shape"]!=[64,28,28]
            or selected["output"]!="image.train.u8"):
            raise ValueError("original image row selection")
        for row in binding["input_pins"]:
            if row["name"]!="INPUT_MANIFEST.json" and manifest["files"][row["name"]]!={k:row[k] for k in ("bytes","sha256")}:
                raise ValueError("original manifest child pin")
        result["phase"]="environment"; torch,np,result["environment"]=environment(binding,work)
        event("environment.ready",dict(tuple=[sys.version.split()[0],str(torch.__version__),np.__version__]))
        natural=repo/"research/ndu_portfolio_continuation_20261229/natural_inputs"
        for path in (natural,natural/"image_reconstruction",natural/"content_ndu_gradient_v1"):
            sys.path.insert(0,str(path))
        image=importlib.import_module("image_models"); model_data=importlib.import_module("model_data")
        if (Path(image.__file__).resolve()!=natural/"image_reconstruction/image_models.py"
            or Path(model_data.__file__).resolve()!=natural/"content_ndu_gradient_v1/model_data.py"):
            raise ValueError("pinned imported producer paths")
        result["phase"]="construct"; work["model_constructions_attempted"]+=1
        model,metadata=model_data.construct("image",dict(payloads=raw),{"image":image},image.pinned_types(repo))
        work["model_constructions_completed"]+=1
        if metadata["parameters"]["dense_forward_macs_per_image"]!=312832:raise ValueError("original MAC quote")
        before=parameter_identity(model,torch)
        if before!=binding["expected_image_tensors"] or len(before)!=22:raise ValueError("22 original parameter words")
        result["parameter_identities_before"]=before; rng=torch.get_rng_state().clone()
        x=torch.frombuffer(bytearray(raw["image.train.u8"]),dtype=torch.uint8).reshape(64,28,28).float().div(255).double()
        target=x.detach().clone()
        if not bool(((x>=0)&(x<=1)).all()):raise ValueError("normalized pixel support")
        work["normalized_pixel_values"]=50176
        def data_words(value):return hashlib.sha256(value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()).hexdigest()
        normalized=dict(source=data_words(x),target=data_words(target),shape=[64,28,28],dtype="torch.float64",device="cpu")
        result["normalized_input_identities_before"]=normalized
        prediction=[]; torch_residual=[]; torch_square=[]; torch_loss=[]
        result["phase"]="forward"
        with torch.no_grad():
            for first in range(0,64,8):
                guard();work["model_batches_attempted"]+=1;work["dense_macs_charged"]+=8*312832
                event("model.begin",dict(first_row=first,rows=8,trace=False))
                model_output=model(x[first:first+8])
                work["model_batches_completed"]+=1;work["model_rows_completed"]+=8
                out=model_output["reconstruction"]
                if (out.dtype!=torch.float64 or out.device.type!="cpu" or tuple(out.shape)!=(8,28,28)
                    or not bool(torch.isfinite(out).all()) or not bool(((out>=0)&(out<=1)).all())):
                    raise ValueError("bounded actual image output")
                prediction.append(out.detach().numpy().copy());event("model.end",dict(first_row=first,rows=8))
                work["torch_pixel_terms_attempted"]+=8*784
                delta=out-target[first:first+8];square=delta.square();loss=square.reshape(8,-1).mean(1)
                torch_residual.append(delta.detach().numpy().copy());torch_square.append(square.detach().numpy().copy())
                torch_loss.append(loss.detach().numpy().copy());work["torch_pixel_terms_completed"]+=8*784
        guard();result["phase"]="numpy_arithmetic"
        pred=np.concatenate(prediction); target_np=target.detach().numpy().copy()
        tr=np.concatenate(torch_residual); ts=np.concatenate(torch_square); tl=np.concatenate(torch_loss)
        work["numpy_pixel_terms_attempted"]+=64*784
        nr=pred-target_np;ns=nr**2;nl=ns.reshape(64,-1).mean(1)
        work["numpy_pixel_terms_completed"]+=64*784
        atoms=-.25-nl;work["numpy_atom_subtractions_completed"]+=64
        values={"IMAGE.target.npy":target_np,"IMAGE.prediction.npy":pred,
                "TORCH.residual.npy":tr,"TORCH.square.npy":ts,"TORCH.loss.npy":tl,
                "NUMPY.residual.npy":nr,"NUMPY.square.npy":ns,"NUMPY.loss.npy":nl,"NUMPY.atom.npy":atoms}
        for name,array in values.items():save_array(name,array,np)
        def words(array):return tuple(np.ascontiguousarray(array).view(np.uint64).reshape(-1).tolist())
        result["same_prediction_elementwise"]=dict(
            residual_words_different=int(np.count_nonzero(tr.view(np.uint64)!=nr.view(np.uint64))),
            square_words_different=int(np.count_nonzero(ts.view(np.uint64)!=ns.view(np.uint64))),
            loss_words_different=int(np.count_nonzero(tl.view(np.uint64)!=nl.view(np.uint64))))
        work.update(residual_word_comparisons=50176,square_word_comparisons=50176,loss_word_comparisons=64)
        history=decode((repo/"HISTORICAL_EVENT_112.json").read_bytes())["payload"]
        if (history["split"]!="train" or history["label"]!="original_mean.update.0.first"
            or history["generation"]!=binding["historical"]["generation"]
            or len(history["image"]["per_example_mse"])!=64):raise ValueError("fixed historical event")
        historical=tuple(struct.unpack("<Q",struct.pack("<d",v))[0] for v in history["image"]["per_example_mse"])
        result["phase"]="exact_saved_word_reductions"
        exact=analyze(words(ts),words(ns),words(tl),words(nl),words(atoms),historical,integer_work)
        document(private/"EXACT_ROWS_AND_IMAGE_MOMENTS.json",exact)
        result["exact_image_moments"]={k:exact[k] for k in ("image_atom_mean","image_atom_second_moment","image_atom_variance")}
        result["exact_comparison_maxima"]={k:v for k,v in exact.items() if k.startswith("maximum_absolute_")}
        result["historical_comparison_scope"]="Old Torch trace=True versus new trace=False; versions differ; neither prediction equality nor pure historical reduction error is established."
        result["same_prediction_reduction_only"]=(result["same_prediction_elementwise"]["residual_words_different"]==0
                                                 and result["same_prediction_elementwise"]["square_words_different"]==0)
        if (work["model_batches_completed"]!=8 or work["dense_macs_charged"]!=20021248
            or integer_work["binary64_word_decodes_completed"]!=100608):raise ValueError("fixed complete work")
        if parameter_identity(model,torch)!=before or not torch.equal(torch.get_rng_state(),rng):
            raise ValueError("model or RNG changed during observation")
        if dict(source=data_words(x),target=data_words(target),shape=[64,28,28],dtype="torch.float64",device="cpu")!=normalized:
            raise ValueError("normalized input content changed")
        result["normalized_input_identities_after"]=normalized
        result["parameter_identities_after"]=before
        guard();result["success"]=True;result["phase"]="complete"
    except BaseException as error:
        result.update(error_type=type(error).__name__,error_message=str(error)[:2048])
        document(private/"FAILURE.private.json",dict(traceback=traceback.format_exc(),work=work,integer_work=integer_work))
    finally:
        signal.alarm(0)
        try:
            if freeze is not None:result["sources_after"]=source_audit(repo,freeze,work)
            if binding is not None:
                result["inputs_after"]={r["name"]:identity(read_exact(inputs/r["name"],r,work,"input_bytes_read")) for r in binding["input_pins"]}
            if result.get("sources_before")!=result.get("sources_after") or result.get("inputs_before")!=result.get("inputs_after"):
                raise ValueError("final source/input identity differs or incomplete")
        except BaseException as error:
            result.update(success=False,final_identity_error=type(error).__name__+": "+str(error))
        result.update(work=work,integer_work=integer_work,arrays=files,elapsed_seconds=time.monotonic()-started,
            final_process_status=process_status(),resource_usage=dict(user_cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime,
            system_cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_stime,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
        document(private/"ARRAY_MANIFEST.json",dict(arrays=files,complete=result["success"]))
        with zipfile.ZipFile(output/"PRIVATE_ARRAYS.zip","x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for path in sorted(private.iterdir()):archive.write(path,path.name)
        with (output/"PRIVATE_ARRAYS.zip").open("rb") as stream:os.fsync(stream.fileno())
        result["private_archive"]=identity((output/"PRIVATE_ARRAYS.zip").read_bytes())
        if result["private_archive"]["bytes"]>4*1024**2:raise ValueError("bounded private archive")
        result.update(elapsed_seconds=time.monotonic()-started,final_process_status=process_status(),
            resource_usage=dict(user_cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                system_cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
        document(output/"RESULT.json",result)
        print(json.dumps(dict(schema=result["schema"],success=result["success"],phase=result["phase"],
                              work=work,elapsed_seconds=result["elapsed_seconds"]),sort_keys=True),flush=True)
    return 0 if result["success"] else 1


if __name__=="__main__":
    raise SystemExit(main())
