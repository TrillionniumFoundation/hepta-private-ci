"""Single fixed synthetic SSE-terminal qualification with complete FD scalars."""
from dataclasses import replace
from pathlib import Path
import argparse
import hashlib
import json
import os
import platform
import resource
import sys
import time

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save(path, value):
    def scalar(x):
        if type(x).__module__ == "numpy" and hasattr(x, "item"):
            return x.item()
        raise TypeError("Unexpected JSON type " + repr(type(x)))
    raw = (json.dumps(value, sort_keys=True, indent=2,
        allow_nan=False, default=scalar) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    assert Path(path).read_bytes() == raw

def main(args):
    started = time.monotonic()
    source = Path(__file__).resolve().parent
    manifest_raw = (source / "SOURCE_MANIFEST.json").read_bytes()
    assert sha(manifest_raw) == args.source_manifest_sha256
    manifest = json.loads(manifest_raw)
    def source_check():
        for name, expected in manifest["files"].items():
            b = (source / name).read_bytes()
            assert {"bytes": len(b), "sha256": sha(b)} == expected
    source_check()
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    sys.path.insert(0, str(source))
    import numpy as np
    import supervised_terminal as st
    protocol = json.loads((source / "PROTOCOL.json").read_bytes())
    out = Path(args.output); out.mkdir(exist_ok=False)
    checks, fds, joint_fds = [], [], []
    calls = {"started": 0, "returned": 0, "rejected": 0}
    def require(condition, label):
        checks.append({"label": label, "passed": bool(condition)})
        if not condition: raise AssertionError(label)
    def reject(function, label):
        try: function()
        except (ValueError, TypeError, FloatingPointError): require(True, label)
        else: require(False, label)
    def array_pin(arrays):
        h = hashlib.sha256()
        for x in arrays:
            h.update(repr((x.dtype.str, x.shape)).encode()); h.update(x.tobytes())
        return h.hexdigest()
    try:
        binding = st.TargetBinding(
            packet_identity=sha(b"synthetic-row-0"),
            target_artifact_sha256=sha(b"explicit-synthetic-integer-labels-v1"),
            baseline_output_identity=sha(b"synthetic-baseline-no-model"),
            alignment_rule_sha256=sha(b"explicit-fixed-labels-no-DP-v1"),
            provenance="synthetic-terminal-qualification",
            text_positions=(1,3,5,7), text_labels=(33,61,94,126),
            numeric_missing=((0,1,17,31),)*3,
            numeric_target_codes=((0,63,128,255),(-32768,-16000,8000,32767),
                                  (255,128,64,0))).validate()
        binding2 = replace(binding, packet_identity=sha(b"synthetic-row-1"))
        terminal = st.SmoothTerminal(manifest["files"]["supervised_terminal.py"]["sha256"],
                                    (binding, binding2)).validate()
        outputs = tuple(np.zeros(shape, dtype="<f8") for shape in st.SHAPES)
        for row in range(64):
            outputs[0][row] = .4 * np.sin(np.arange(257)*.07 + row*.13)
        for m in (1,2,3):
            outputs[m][:] = .3*np.sin(np.arange(outputs[m].size)*.017 + m)
            outputs[m][list(binding.numeric_missing[m-1])] = (
                np.asarray([-.7,-.2,.4,.8]) * (1.0 if m != 3 else -.8))
        before = array_pin(outputs)
        def evaluate(rows=outputs, row_index=0, packet=None, identity=None):
            calls["started"] += 1
            try:
                value = terminal.evaluate(row_index, rows,
                    packet_identity=(terminal.bindings[row_index].packet_identity
                        if packet is None and type(row_index) is int and row_index in (0,1) else packet),
                    output_identity=(array_pin(rows) if identity is None else identity))
            except (ValueError,TypeError,FloatingPointError):
                calls["rejected"] += 1; raise
            calls["returned"] += 1
            return value
        save(out/"DEFINITION.json", terminal.definition)
        with (out/"SYNTHETIC_INPUTS.npz").open("xb") as f:
            np.savez_compressed(f, **{"mode"+str(m):x for m,x in enumerate(outputs)})
        centre = evaluate()
        with (out/"CENTRE_GRADIENTS.npz").open("xb") as f:
            np.savez_compressed(f, **{"mode"+str(m):x for m,x in enumerate(centre["output_gradient"])})
        coordinates = [(0,(p,c)) for p in binding.text_positions for c in range(33,127)]
        coordinates += [(m,(p,)) for m in (1,2,3) for p in binding.numeric_missing[m-1]]
        require(len(coordinates)==388, "all_388_selected_coordinates")
        for m, coordinate in coordinates:
            ad = float(centre["output_gradient"][m][coordinate])
            require(ad != 0.0, "nonzero_%d_%s"%(m,coordinate))
            for h in protocol["fd_steps"]:
                values, ids = [], []
                for sign in (1,-1):
                    changed = list(outputs); changed[m] = outputs[m].copy()
                    changed[m][coordinate] += sign*h
                    returned = evaluate(tuple(changed))
                    values.append(float(returned["value"])); ids.append(returned["output_identity"])
                fd = (values[0]-values[1])/(2*h)
                error = abs(fd-ad)
                tolerance = protocol["absolute_tolerance"]+protocol["relative_tolerance"]*max(abs(fd),abs(ad))
                fds.append({"mode":m,"coordinate":coordinate,"h":h,"analytic":ad,
                    "plus":values[0],"minus":values[1],"plus_output_identity":ids[0],
                    "minus_output_identity":ids[1],"finite_difference":fd,
                    "absolute_error":error,"tolerance":tolerance,"passed":bool(error<=tolerance)})
                require(error<=tolerance,"output_fd_%d_%s_%s"%(m,coordinate,h))
        require(len(fds)==776,"fixed_776_output_checks")
        qualities = np.asarray([.23,.45,.82,.63],dtype="<f8")
        qvalue,qbar,tilt = st.joint_quality(qualities)
        for coordinate in range(4):
            for h in protocol["fd_steps"]:
                plus,minus=qualities.copy(),qualities.copy()
                plus[coordinate]+=h;minus[coordinate]-=h
                vp,vm=st.joint_quality(plus)[0],st.joint_quality(minus)[0]
                fd=(vp-vm)/(2*h);ad=float(qbar[coordinate]);error=abs(fd-ad)
                tolerance=protocol["absolute_tolerance"]+protocol["relative_tolerance"]*max(abs(fd),abs(ad))
                joint_fds.append({"coordinate":coordinate,"h":h,
                    "base_qualities":qualities.tolist(),"plus_qualities":plus.tolist(),
                    "minus_qualities":minus.tolist(),"plus":vp,"minus":vm,
                    "analytic":ad,"finite_difference":fd,"absolute_error":error,
                    "tolerance":tolerance,"passed":bool(error<=tolerance)})
                require(error<=tolerance,"joint_fd_%d_%s"%(coordinate,h))
        require(len(joint_fds)==8,"fixed_8_joint_checks")
        require(abs(float(qbar.sum())-1)<1e-15 and np.all(qbar>=.125) and np.all(qbar<=.625),
                "joint_positive_translation_gradient")
        require(float(evaluate(row_index=1)["value"])==float(centre["value"]),"second_row_binding")
        for m in range(4):
            selected=np.zeros(st.SHAPES[m],dtype=bool)
            if m==0:selected[np.asarray(binding.text_positions),33:127]=True
            else:selected[list(binding.numeric_missing[m-1])]=True
            require(np.count_nonzero(centre["output_gradient"][m][~selected])==0,
                    "unselected_zero_%d"%m)
            require(not centre["output_gradient"][m].flags.writeable,"owned_readonly_%d"%m)
        require(array_pin(outputs)==before,"inputs_unchanged")
        require(centre["terminal_definition_identity"]==terminal.identity and
                centre["target_binding_identity"]==binding.identity and
                centre["hard_gradient"] is False,"separate_SSE_profile_identity")
        shifted=list(outputs);shifted[0]=outputs[0].copy()
        shifted[0][np.asarray(binding.text_positions),33:127]+=17
        require(abs(float(evaluate(tuple(shifted))["value"])-float(centre["value"]))<1e-15,
                "text_softmax_shift_invariant")
        for q in (np.zeros(4),np.ones(4),np.asarray([0.,1.,1.,1.]),np.full(4,.5)):
            value,bar,weights=st.joint_quality(q)
            require(0<=value<=1 and abs(float(bar.sum())-1)<1e-15,"joint_boundary_"+repr(q.tolist()))
        endpoint=list(outputs)
        for m in (1,2,3):
            endpoint[m]=outputs[m].copy()
            endpoint[m][list(binding.numeric_missing[m-1])]=[-1,1,-1,1]
        require(all(0<=q<=1 for q in evaluate(tuple(endpoint))["qualities"]),
                "codec_endpoints_including_target_minus32768")
        exact_binding=replace(binding,numeric_target_codes=((0,255,0,255),
            (-32767,32767,-32767,32767),(0,255,0,255)))
        exact_terminal=st.SmoothTerminal(terminal.source_sha256,(exact_binding,binding2)).validate()
        exact=exact_terminal.evaluate(0,tuple(endpoint),
            packet_identity=binding.packet_identity,output_identity=array_pin(endpoint))
        require(all(np.count_nonzero(x)==0 for x in exact["output_gradient"][1:]),"zero_SSE_residual_gradient")
        for k in range(3):
            ids=np.asarray(binding.numeric_missing[k]);target=np.asarray(binding.numeric_target_codes[k])
            raw=st.SCALES[k]*outputs[k+1][ids]+st.OFFSETS[k]
            d=(raw-target)/st.DENOMINATORS[k]
            direct=1-float(np.dot(d,d))/st.LENGTHS[k]
            require(abs(direct-float(centre["qualities"][k+1]))<=1e-15,"independent_numeric_SSE_value_%d"%k)
            hard=1-float(np.sum(((np.rint(raw)-target)/st.DENOMINATORS[k])**2))/st.LENGTHS[k]
            bound=len(ids)/st.LENGTHS[k]*(1/st.DENOMINATORS[k]+.25/st.DENOMINATORS[k]**2)
            require(abs(direct-hard)<=bound+1e-15,"SSE_quantization_bound_%d"%k)
        reject(lambda:replace(binding,text_labels=(32,61,94,126)).validate(),"reject_ASCII")
        reject(lambda:replace(binding,text_positions=(1,1,5,7)).validate(),"reject_duplicate_text")
        reject(lambda:replace(binding,numeric_target_codes=((0,63,128,256),)+binding.numeric_target_codes[1:]).validate(),"reject_image_code")
        reject(lambda:replace(binding,numeric_target_codes=(binding.numeric_target_codes[0],
            (-32769,-16000,8000,32767),binding.numeric_target_codes[2])).validate(),"reject_audio_code")
        reject(lambda:replace(binding,numeric_missing=((0,1,17,17),)+binding.numeric_missing[1:]).validate(),"reject_duplicate_numeric")
        reject(lambda:st.SmoothTerminal(terminal.source_sha256,(binding,binding)).validate(),"reject_duplicate_packet")
        reject(lambda:evaluate(packet=sha(b"wrong-packet")),"reject_packet")
        reject(lambda:evaluate(row_index=True),"reject_boolean_row")
        reject(lambda:evaluate(identity="bad"),"reject_output_identity")
        bad=list(outputs);bad[0]=outputs[0].astype("<f4")
        reject(lambda:evaluate(tuple(bad)),"reject_dtype")
        bad=list(outputs);bad[0]=outputs[0].reshape(-1)
        reject(lambda:evaluate(tuple(bad)),"reject_shape")
        bad=list(outputs);bad[2]=outputs[2].copy();bad[2][0]=1.0001
        reject(lambda:evaluate(tuple(bad)),"reject_range")
        bad=list(outputs);bad[1]=outputs[1].copy();bad[1][0]=np.nan
        reject(lambda:evaluate(tuple(bad)),"reject_nonfinite")
        reject(lambda:st.joint_quality(np.asarray([0.,0.,0.,-1e-12])),"reject_quality")
        source_check()
        save(out/"OUTPUT_COORDINATE_FD.json",fds)
        save(out/"JOINT_FD.json",joint_fds)
        save(out/"CHECKS.json",checks)
        result={"schema":"ndu.mm4.supervised-SSE-terminal.synthetic-qualification.v3",
            "passed":True,"source_manifest_sha256":args.source_manifest_sha256,
            "terminal_definition_identity":terminal.identity,
            "output_coordinates":len(coordinates),"output_fd_checks":len(fds),
            "joint_fd_checks":len(joint_fds),"checks":len(checks),
            "complete_plus_minus_scalars_retained":True,
            "max_output_fd_error":max(x["absolute_error"] for x in fds),
            "max_joint_fd_error":max(x["absolute_error"] for x in joint_fds),
            "centre_value":float(centre["value"]),"centre_qualities":centre["qualities"].tolist(),
            "centre_quality_gradient":centre["quality_gradient"].tolist(),
            "calls":calls,"additional_exact_endpoint_evaluation":1,
            "wall_seconds":time.monotonic()-started,
            "runtime":{"python":platform.python_version(),"numpy":np.__version__},
            "scope":{"synthetic_inputs_and_labels_only":True,"full_original_output_shapes":True,
                "actual_target_reads":0,"model_forwards":0,"native_calls":0,"optimizer_steps":0,
                "actual_saved_checkpoint_execution":False,"actual_alignment_qualified":False,
                "new_SSE_profile_not_relabelled_L1":True,"hard_text_gradient":False,
                "hard_joint_min_gradient":False,"global_optimality_claim":False}}
        save(out/"RESULT.json",result)
        files={p.name:{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
               for p in sorted(out.iterdir()) if p.is_file()}
        save(out/"FILE_MANIFEST.json",{"files":files,"original_sources":manifest})
        print(json.dumps(result,sort_keys=True),flush=True)
    except BaseException as error:
        save(out/"FAILED.json",{"type":type(error).__name__,"message":str(error),
            "checks":checks,"completed_output_fd":fds,"completed_joint_fd":joint_fds,
            "calls":calls,"automatic_retry":False})
        raise

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source-manifest-sha256",required=True)
    p.add_argument("--output",required=True)
    main(p.parse_args())
