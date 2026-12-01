"""Compare independent full-device data with both raw-input native executables."""
import argparse
import base64
import hashlib
import json
import struct
import zlib
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
COUNT = 3498


def sha(data):
    return hashlib.sha256(data).hexdigest()


def decoded(encoded, dtype, shape):
    assert encoded["dtype"] == np.dtype(dtype).name and encoded["shape"] == list(shape)
    raw = zlib.decompress(base64.b64decode(encoded["data"],validate=True))
    assert len(raw) == np.dtype(dtype).itemsize * np.prod(shape)
    assert sha(raw) == encoded["sha256"]
    return np.frombuffer(raw,dtype=dtype).reshape(shape)


def read_cold(compressed, summary):
    data = zlib.decompress(compressed.read_bytes())
    assert sha(data) == summary["wire_output_sha256"]
    assert data[:8] == b"PENLOG01" and struct.unpack_from("<I",data,8) == (COUNT,)
    dt = np.dtype([("class","u1"),("spikes","<u2"),("logits","<f4",(10,))])
    a = np.frombuffer(data[12:],dtype=dt)
    assert len(a) == COUNT and np.array_equal(a["class"],a["logits"].argmax(1))
    return a


def compare_reference(reference, traces):
    logits = decoded(reference["logits"],"<f4",(COUNT,10))
    classes = decoded(reference["classes"],"u1",(COUNT,))
    correct = decoded(reference["correct_by_record"],"u1",(COUNT,))
    spike = decoded(reference["spikes"],"<i2",(COUNT,))
    assert np.isfinite(logits).all() and np.array_equal(logits.argmax(1),classes)
    assert (correct<=1).all() and reference["correct"] == correct.sum()
    assert (spike>=0).all() and (spike<=8*24).all()
    summary = {"device_correct":int(correct.sum()),"device_total_spikes":int(spike.sum()),
               "cuda_class_sha256":sha(classes.tobytes()),"cuda_logits_sha256":sha(logits.tobytes())}
    for name, a in traces.items():
        delta = np.abs(a["logits"]-logits)
        top_two = np.sort(logits,axis=1)[:,-2:]
        margin = top_two[:,1]-top_two[:,0]
        gaps = np.flatnonzero(a["class"]!=classes)
        summary[name] = {
            "class_agree":int(COUNT-len(gaps)),"spike_agree":int((spike==a["spikes"]).sum()),
            "logits_bitwise_agree":int((logits.view("<u4")==a["logits"].view("<u4")).sum()),
            "max_absolute_logit":float(delta.max()),"mean_absolute_logit":float(delta.mean()),
            "p99_absolute_logit":float(np.quantile(delta,.99)),"logits_within_0003":int((delta<=.003).sum()),
            "class_disagreements":[{"index":int(i),"cuda":int(classes[i]),"native":int(a["class"][i]),
                "cuda_margin":float(margin[i]),"cuda_correct":bool(correct[i])} for i in gaps],
            "smallest_cuda_top2_margin":float(margin.min()),
            "rows_top2_margin_above_twice_local_max_error":int((margin>2*delta.max(axis=1)).sum())}
    return summary


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("device_result",type=Path)
    parser.add_argument("--out",type=Path,default=HERE/"gpu_vs_native.json")
    parser.add_argument("--preflight-cpu",action="store_true")
    args=parser.parse_args()
    payload=json.loads(args.device_result.read_text())
    source=json.loads((HERE.parent/"gpu_pen/gpu_result.json").read_text())
    phase=next(r for r in source["rows"] if r["name"]=="phase")
    assert payload["schema"]=="hepta-pen-frozen-replay-v1"
    assert payload["test_records"]==COUNT and payload["device"]==("cpu" if args.preflight_cpu else "cuda")
    assert payload["fixture_sha256"]==source["fixture_sha"]
    assert payload["model_sha256"]==sha((HERE/"phase.bin").read_bytes())
    paths={"aten":"gpu_aten_replay.json","scalar":"gpu_rust_replay.json"}
    summaries={name:json.loads((HERE/path).read_text()) for name,path in paths.items()}
    traces={name:read_cold(HERE/(name+"_predictions.zlib"),summary) for name,summary in summaries.items()}
    snap=decoded(payload["original"]["first25_device_separate_batch"],"<f4",(25,10))
    train_snap=np.asarray(phase["replay25"],dtype="<f4")
    output={
        "source_device":payload["device"],"device_name":payload["device_name"],"device_torch":payload["torch"],
        "cuda_result_sha256":sha(args.device_result.read_bytes()),"training_result_sha256":sha((HERE.parent/"gpu_pen/gpu_result.json").read_bytes()),
        "model_sha256":payload["model_sha256"],"fixture_sha256":payload["fixture_sha256"],
        "training_normalization_matches_exported":payload["training_normalization_matches_exported"],
        "training_mean":payload["training_mean"],"training_sd":payload["training_sd"],
        "original_training_correct":phase["full"][0],"repeat_correct":payload["original"]["correct"],
        "independent_first25_same_as_training_max_abs":float(np.abs(snap-train_snap).max()),
        "independent_first25_bitwise_agree_with_training":int((snap.view("<u4")==train_snap.view("<u4")).sum()),
        "gpu_training_normalization":compare_reference(payload["original"],traces),
        "exported_normalization":None
    }
    if not payload["training_normalization_matches_exported"]:
        output["exported_normalization"]=compare_reference(payload["exported_norm_if_different"],traces)
    args.out.write_text(json.dumps(output,indent=2,allow_nan=False)+"\n")
    print(json.dumps({name:output["gpu_training_normalization"][name]["class_agree"] for name in paths}))


if __name__=="__main__":
    main()
