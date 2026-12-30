"""Frozen original evidence and actual parameter/input identity guards."""
import hashlib
import io
import json
from pathlib import Path
import torch

PUBLIC_PINS = {
    "content.QUALIFICATION.json": (67358, "f353c465399270c6466348a18eb3d23d6b2f5fd6516d7ffd5155e5ffc49c5dc9"),
    "content.RUN_RECEIPT.json": (21190, "a7d8f4e98ad393cfa5c55276eb7eadaf9c7ab4aa9aeb46080a294bd6121e9d13"),
    "content.PUBLIC_REVIEW.json": (9421, "ccf1d7cce26fd2de8bd044dbc9fabd8255140d8f26ea07a1be7bae9df19008ae"),
    "content.TENSOR_REVIEW.json": (288539, "8287be695944970d501e69701384667410c8d5679c266d4806d799251d4ae9e2"),
}
TENSOR_PINS = {
    "image.base.pt": (65161, "d390dc7ed833802c2fa79e10d765f1d34c1c52d7d3d2f90f688508f9c3c8fe94"),
    "image.AD_GRADIENTS.pt": (626898, "5222e4ba94bfb093f851ee3917205d5d597b5319d686ce7a071c6077a6e14a22"),
    "speech.base.pt": (208009, "583444c8f91d10b40af18f16a8ae05fc5dc60bd3794bcf857d8d883bf328b5c1"),
    "speech.AD_GRADIENTS.pt": (2607186, "4c30abc8069405503fcf8ba65e9aaea8841d008305466fa3e8436be7ec1056eb"),
}
ATOL, RTOL = 2e-12, 2e-10


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def tensor_bytes(value):
    return value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()


def tensor_identity(value):
    if not isinstance(value,torch.Tensor) or value.device.type!="cpu":
        raise ValueError("actual CPU tensor required")
    return dict(shape=list(value.shape),dtype=str(value.dtype),
        sha256=hashlib.sha256(tensor_bytes(value)).hexdigest())


def exact_file(path, expected):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size!=expected[0] or expected[0]>4*1024*1024:
        raise ValueError("bounded exact prior file: "+str(path))
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected[1]:
        raise ValueError("prior byte identity: "+str(path))
    return raw


def prior_evidence(directory, manifest_sha):
    root=Path(directory); path=root/"PRIOR_MANIFEST_V1.json"
    if path.is_symlink() or not path.is_file() or path.stat().st_size>65536:
        raise ValueError("bounded prior manifest")
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=manifest_sha:
        raise ValueError("prior manifest identity")
    manifest=json.loads(raw);pins={**PUBLIC_PINS,**TENSOR_PINS}
    if (manifest.get("schema")!="hepta.global-law-gradient-priors.v1"
            or set(manifest.get("files",{}))!=set(pins)):
        raise ValueError("exact four public and four private prior artifacts")
    docs,observed={},{}
    for name,pin in sorted(pins.items()):
        if manifest["files"][name]!=dict(bytes=pin[0],sha256=pin[1]):
            raise ValueError("prior declaration")
        data=exact_file(root/name,pin);observed[name]=dict(bytes=len(data),sha256=pin[1])
        if name in PUBLIC_PINS:
            docs[name]=json.loads(data)
    q=docs["content.QUALIFICATION.json"];run=docs["content.RUN_RECEIPT.json"]
    tensor=docs["content.TENSOR_REVIEW.json"];public=docs["content.PUBLIC_REVIEW.json"]
    if (q.get("passed") is not True or q.get("model_forwards")!=28 or q.get("training_updates")!=0
            or run.get("passed") is not True or run.get("scientific_execution_attempts")!=1
            or tensor.get("passed") is not True or tensor.get("checks")!=3331
            or public.get("passed") is not True):
        raise ValueError("completed original content evidence required")
    for name,pin in TENSOR_PINS.items():
        if q["private_tensor_files"][name]!=dict(bytes=pin[0],sha256=pin[1]):
            raise ValueError("original qualification does not bind oracle tensor")
    reports={row["kind"]:row for row in q["reports"]}
    if set(reports)!={"image","speech"} or not all(row["passed"] is True for row in reports.values()):
        raise ValueError("two original completed modality records")
    return dict(identities=observed,input_manifest_sha256=q["input_manifest_sha256"],
        utility={kind:reports[kind]["utility"] for kind in reports})


def load_oracle(directory, kind):
    result={}
    for tag in ("base","AD_GRADIENTS"):
        name=kind+"."+tag+".pt"
        data=exact_file(Path(directory)/name,TENSOR_PINS[name])
        result[tag]=torch.load(io.BytesIO(data),map_location="cpu",weights_only=True)
    if (set(result["base"])!={"output","continuation","per_example_loss"}
            or set(result["AD_GRADIENTS"])!={"parameters","paths"}):
        raise ValueError("exact original private oracle schema")
    return result


def model_identity(model):
    return dict(configuration=json.loads(canonical(model.configuration)),
        states={name:tensor_identity(value) for name,value in sorted(model.state_dict().items())},
        parameters={name:dict(active=value.requires_grad,grad_is_none=value.grad is None,
                             **tensor_identity(value))
                    for name,value in sorted(model.named_parameters())},
        modules={name:dict(type=type(module).__module__+"."+type(module).__qualname__,
                           training=module.training) for name,module in model.named_modules()},
        rng=tensor_identity(torch.get_rng_state()))


def object_fence(model):
    return tuple((name,id(value),value._version,value.requires_grad)
                 for name,value in sorted(list(model.named_parameters())+list(model.named_buffers())))


def same_generation(model, contract, fence):
    if canonical(model_identity(model))!=canonical(contract) or object_fence(model)!=fence:
        raise ValueError("actual model, parameters, buffers, modes or RNG changed")
    return True


def generation(model, source, target, lengths, source_freeze_sha, input_manifest_sha):
    contract=model_identity(model);fence=object_fence(model)
    external=dict(model=contract,source=tensor_identity(source),target=tensor_identity(target),
        lengths=None if lengths is None else tensor_identity(lengths),
        source_freeze_sha256=source_freeze_sha,input_manifest_sha256=input_manifest_sha,
        torch=str(torch.__version__),chunks=[[0,2],[2,4]],atoms=4)
    return hashlib.sha256(canonical(external)).hexdigest(),contract,fence,external


def numerical_pair(actual, expected):
    if (not isinstance(actual,torch.Tensor) or not isinstance(expected,torch.Tensor)
            or actual.shape!=expected.shape or actual.dtype!=expected.dtype
            or actual.device.type!="cpu" or expected.device.type!="cpu"
            or not bool(torch.isfinite(actual).all() and torch.isfinite(expected).all())):
        return dict(passed=False,reason="shape/dtype/device/finiteness",max_absolute_error=None)
    difference=(actual.detach()-expected.detach()).abs()
    return dict(passed=bool(torch.allclose(actual,expected,atol=ATOL,rtol=RTOL)),
        max_absolute_error=float(difference.max()) if difference.numel() else 0.,
        atol=ATOL,rtol=RTOL,bitwise=tensor_bytes(actual)==tensor_bytes(expected))


def output_snapshot(output):
    return dict(reconstruction=output["reconstruction"].detach().clone(),
        latent=output["latent"].detach().clone(),encoded=output["encoded"].detach().clone(),
        states=[value.detach().clone() for value in output["states"]])


def output_compare(actual, reference, start=0, stop=None, exact=False):
    records={}
    for name in ("reconstruction","latent","encoded"):
        expected=reference[name][start:stop]
        records[name]=numerical_pair(actual[name],expected)
    if len(actual["states"])!=4 or len(reference["states"])!=4:
        raise ValueError("four original fast-state tensors")
    for i,(left,right) in enumerate(zip(actual["states"],reference["states"])):
        records["state."+str(i)]=numerical_pair(left,right[start:stop])
    passed=all(row["passed"] and (row["bitwise"] or not exact) for row in records.values())
    return dict(passed=passed,requires_bitwise=exact,tensors=records)
