"""Read declared natural windows into the original Hepta generator."""
import argparse,hashlib,io,json,tarfile
from pathlib import Path

import numpy as np
import torch
from history_only_controller_v1.forward import complete_history_path,file_sha,write_json
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from run_intervention import configure_model,make_policy


def load_windows(path):
    assert file_sha(path)=='d4aceebb3590cf007dac20e5dcd3db81f39ade77de0883155cf904c88d10cf2b'
    with tarfile.open(path) as tar:
        index=json.load(tar.extractfile("INDEX.json"))
        assert set(tar.getnames())=={"INDEX.json"}|{row["stem"]+".npz" for row in index["examples"]}
        for row in index["examples"]:
            blob=tar.extractfile(row["stem"]+".npz").read()
            assert hashlib.sha256(blob).hexdigest()==row["canonical_public_sha256"]
            with np.load(io.BytesIO(blob),allow_pickle=False) as npz:
                yield row,{k:torch.from_numpy(npz[k].copy()).unsqueeze(0) for k in npz.files},index["lexicon"]


def position_proposal(model,public):
    """One parameter-free, order-sensitive replacement for the original token pool."""
    frames=public["video"].reshape(4,3,16,16);masks=public["video_mask"].reshape_as(frames)
    image=model.image_encoder(torch.cat((public["image"],public["image_mask"]),1).flatten(1))
    video=model.video_encoder(model.image_encoder(torch.cat((frames,masks),1).flatten(1)).reshape(1,-1))
    audio=model.audio_encoder(torch.cat((public["audio"],public["audio_mask"]),-1))
    embeds=model.token_encoder(public["tokens"])
    positions=torch.arange(1,embeds.shape[1]+1,dtype=embeds.dtype).reshape(1,-1,1)
    text=(embeds*positions).sum(1)/positions.sum()
    return model.encoder_fusion(torch.cat((image,audio,video,text),-1))


def execute(root, src, parent, retained, output):
    plan=json.loads((root/"PLAN.json").read_bytes())
    assert file_sha(parent/"run_intervention.py")=="b3e54ab60496992841cdfc5b1ace8b0d74aa6fca7b310dc46f0855412349fc4f"
    assert file_sha(src/"HISTORY_CONTROLLER_SOURCE_MANIFEST.json")=="c53b70db7d152ed8bf98f95514a5272e4ce8dd0f4fb01565062e034ed0c66ea8"
    checkpoint=plan["checkpoint"]
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    model,_=configure_model(retained,{"ancestor":"hepta-17-32","checkpoint_sha256":checkpoint})
    output.mkdir(exist_ok=False)
    initial=tensor_digest(model.state_dict())
    results=[]
    for i,(row,public,lex) in enumerate(load_windows(root/"features.tar.xz")):
        saved={}
        inputs,contexts,proposals=[],[],[]
        streams={"policy_seed":9200000+10*i,"core_seeds":[9200001+10*i,9200002+10*i,9200003+10*i],"emission_seed":9200004+10*i}
        for condition,words in [("utterance",row["words"]),("blue-first",plan["pairs"][0]),("red-first",plan["pairs"][1])]:
            inputs.append({**public,"tokens":torch.tensor([[lex[w] for w in words]],dtype=torch.long)})
            x=inputs[-1]
            own=output/row["stem"]/condition
            own.mkdir(parents=True,exist_ok=False)
            policy=make_policy(x,"text"); policy_file=own/"POLICY.json"
            write_json(policy_file,policy.payload())
            with torch.no_grad():
                state=model.encode(x)
                contexts.append(state.context.detach().numpy().copy())
                proposals.append(position_proposal(model,x).detach().numpy().copy())
                observation,receipt=complete_history_path(model,x,policy,policy_file,streams,own/"path",{"public_sha":tensor_digest(x),"original_clip":row["source_sha256"],"checkpoint":checkpoint,"study":plan["study"]})
            delivery,media=read_observation(own/"path/media")
            assert set(media)=={"text","image","audio","video"} and all(np.array_equal(delivery[k],observation[k]) for k in delivery)
            assert receipt["service_account"]["spent_service_credits"]==130 and len(receipt["history_word"])==2
            saved[condition]={"words":words,"public_sha":tensor_digest(x),"context_sha":tensor_digest(state.context),
                 "media":media,"actual_registered_text":(own/"path/media/text.txt").read_text().strip(),"history_word":receipt["history_word"]}
        assert saved["blue-first"]["public_sha"]!=saved["red-first"]["public_sha"]
        equal={k:saved["blue-first"]["media"][k]==saved["red-first"]["media"][k] for k in saved["blue-first"]["media"]}
        results.append({"stem":row["stem"],"paths":saved,"reversed_prompt_content_linf":float(np.max(np.abs(contexts[1]-contexts[2]))),
                "position_proposal_linf":float(np.max(np.abs(proposals[1]-proposals[2]))),"same_delivered_media_by_modality":equal,
                "literal_source_transcript_match":saved["utterance"]["actual_registered_text"]==" ".join(row["words"]),
                "same_paired_event_history":saved["blue-first"]["history_word"]==saved["red-first"]["history_word"]})
    assert len(results)==11 and tensor_digest(model.state_dict())==initial
    files={p.relative_to(output).as_posix():{"bytes":p.stat().st_size,"sha256":file_sha(p)} for p in sorted(output.rglob("*")) if p.is_file()}
    assert sum(n.endswith("/PATH.json") for n in files)==33 and sum("/media/" in n for n in files)==132
    write_json(output/"ALL_ORIGINALS.json",files)
    write_json(output/"RESULT.json",{"status":"complete","source_movies":11,"paths":33,"registered_media":132,"data_driven_updates":0,
           "original_file_count":len(files),"raw_bytes":sum(v["bytes"] for v in files.values()),"inventory_sha":file_sha(output/"ALL_ORIGINALS.json"),
           "paired_context_linf_max":max(r["reversed_prompt_content_linf"] for r in results),
           "positional_linf_min":min(r["position_proposal_linf"] for r in results),
           "paired_media_equal_count":sum(sum(v for v in r["same_delivered_media_by_modality"].values()) for r in results),
           "literal_transcript_matches":sum(r["literal_source_transcript_match"] for r in results),"results":results})


if __name__=="__main__":
    import sys
    execute(*(Path(p) for p in sys.argv[1:]))
