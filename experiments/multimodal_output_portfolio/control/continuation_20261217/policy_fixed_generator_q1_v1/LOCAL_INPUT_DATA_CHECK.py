import hashlib,json,math,struct
from pathlib import Path
root=Path("/tmp/hepta_ndu_20261217/policy_coordinate_inner_originals_60")
old_path=Path("/tmp/hepta_ndu_20261217/hildreth_slot_batch_490_originals/three_root_hildreth_slot_batch_v2/calculation/checkpoints/joint_gated_proposal_01.f32le")
expected={"manifest":{"bytes":8831,"sha256":"b4e1b3cd0f485cf50fa85259691f9535ee62ecb48bb889f0775e0cba58c35117"},"result":{"bytes":10785,"sha256":"bcb37d6f4c028c3f292bdad704e19670253a0c840dcdbb43ec204f7d64d121c3"},"selection":{"bytes":22933,"sha256":"9a11814583fd32104bdec5cdb1fbbae3f4491455eb62542fbe3eb06ae028eece"},"word_diff":{"bytes":15606,"sha256":"3a158a53e1afe0d90a0c730da61564c91a30dc9aaa472043c02e961e2f10c7a5"},"layout":{"bytes":1234,"sha256":"1c6a70dfd8cc897f2f231437ff1942665a9fe0fd1cf69388f627dbcdea033714"},"selected_checkpoint":{"bytes":3308492,"sha256":"ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2"},"selected_policy":{"bytes":460,"sha256":"dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"},"baseline_policy":{"bytes":460,"sha256":"faf1524721baf4c90176c2d73e33eb7e989152b1410dc7b7bef8c55845e49b07"},"baseline_checkpoint":{"bytes":3308492,"sha256":"dfa478a6641996d7025a09b2ca87d97b695b013670e8e43ecbc9d66a1d6d604e"}}
names={"manifest":"ARTIFACT_MANIFEST.json","result":"result.json","selection":"selection.json","word_diff":"policy_word_diff.json","layout":"baseline_layout.original.json","selected_checkpoint":"selected_checkpoint.f32le","selected_policy":"selected_policy.f32le","baseline_policy":"baseline_policy.f32le"}
raw={}; originals=[]
for role,wanted in expected.items():
    path=old_path if role=="baseline_checkpoint" else root/names[role]
    before=path.stat(); body=path.read_bytes(); after=path.stat()
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    ident={"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}
    assert stamp(before)==stamp(after) and ident==wanted
    raw[role]=body; originals.append({"role":role,"local_path":str(path),**ident})
layout=json.loads(raw["layout"]); selected=raw["selected_checkpoint"]; old=raw["baseline_checkpoint"]
assert layout["sha256"]==hashlib.sha256(old).hexdigest()
shapes=[("adapter_w",[4,4,768]),("adapter_b",[4,4]),("flow1_w",[32,44]),("flow1_b",[32]),("flow2_w",[16,32]),("flow2_b",[16]),("policy_w",[5,22]),("policy_b",[5])]
shapes += [(f"head{m}_{kind}",[d,16] if kind=="w" else [d]) for m,d in enumerate((16448,3072,16000,12288)) for kind in ("w","b")]
offset=0; rows=[]
for name,shape in shapes:
    size=4*math.prod(shape); rows.append({"name":name,"shape":shape,"offset":offset,"bytes":size}); offset+=size
assert layout["layout"]==rows and offset==3308492 and layout["parameters"]==827123 and layout["initial_fusion"]=="typed-text-image-audio-video-4x768-to-4x4-v2" and layout["static_output_feedback"] is False
assert selected[57088:57548]==raw["selected_policy"] and old[57088:57548]==raw["baseline_policy"]
assert selected[:57088]==old[:57088] and selected[57548:]==old[57548:]
assert all(math.isfinite(v) and abs(v)<=4 for v, in struct.iter_unpack("<f",selected))
changes=[i for i in range(115) if selected[57088+4*i:57092+4*i]!=old[57088+4*i:57092+4*i]]
assert changes==[106]
s=json.loads(raw["selection"])["best_all_policy"]
assert s["interval"]["input_sha256"]=="494442c9a0e9e5ca2396606d8d721404a8e13a7b65ea4f1e704f0d8fab2996b7"
assert len(s["node_counts"])==72 and len(s["all_canonical_leaf_counts"])==584 and len(bytes.fromhex(s["node_policy_f32le_hex"]))==1440
print(json.dumps({"schema":"hepta.policy-generator.actual-input-data-check.v1","passed":True,"originals":originals,"unique_input_bytes":sum(map(len,raw.values())),"layout_rows":rows,"f32_words_finite_in_box":827123,"policy_words":115,"generator_words":827008,"policy_range":[57088,57548],"generator_bytes_identical":3308032,"changed_policy_coordinates":changes,"old_layout_belongs_to_old_checkpoint":True,"selected_train_nodes":72,"selected_train_leaves":584,"candidate_or_model_executed":False,"torch_or_ast_imported":False},sort_keys=True))
