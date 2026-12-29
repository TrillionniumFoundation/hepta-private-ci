"""Compact reusable N2 words, serialized only after original capture admission."""
import base64
import io
from pathlib import Path
import numpy as np
import ntrain_parameters as parameters
from integration_io import write,save
from integration_inputs import paths

def retain_fixture(fixture,output):
    output=Path(output)
    arrays=dict(parameters.from_owner(fixture["owner"]))
    arrays.update(kernel_weight=fixture["kernel"].weight,kernel_bias=fixture["kernel"].bias,
                  embedding=fixture["embedding"],missing=fixture["missing"])
    for j,path in enumerate(paths()):
        arrays["gross_%02d"%j]=fixture["gross"][path]
        arrays["moment_%02d"%j]=fixture["moments"][path]
    stream=io.BytesIO();np.savez(stream,**arrays);raw=stream.getvalue()
    if len(raw)>16<<20:raise ValueError("Compact N2 word package cap")
    rec=write(output/"N2_INPUT_WORDS.npz",raw)
    packets=[]
    for packet in fixture["packets"]:
        packets.append({"identity":packet.identity,"memories":[
            {"mode":m.mode,"raw_base64":base64.b64encode(m.raw).decode("ascii"),
             "values":m.values,"missing":m.missing,"sha256":m.sha256} for m in packet.memories]})
    data={"schema":"ndu.native-c0.compact-N2-input.v1","npz":rec,
        "arrays":{k:{"dtype":a.dtype.str,"shape":a.shape,"bytes":a.nbytes} for k,a in arrays.items()},
        "owner_identity":fixture["owner"].identity,"input_owner_identity":fixture["owner"].input_weights.identity,
        "head_owner_identity":fixture["owner"].head_owner.identity,"kernel_source":fixture["kernel"].source_id,
        "parameter_names":parameters.NAMES,"parameter_words":825327,"paths":paths(),"packets":packets,
        "provenance":fixture["provenance"],"new_model_target_or_eval_calls":0,
        "source_law":"Original paired372 first two train rows; no new initializer or owner adoption"}
    meta=save(output/"N2_INPUT_BINDING.json",data)
    return {"npz":rec,"binding":meta,"members":len(arrays),"owner":fixture["owner"].identity,
            "parameter_words":825327,"rows":2,"original_packet_count":2}
