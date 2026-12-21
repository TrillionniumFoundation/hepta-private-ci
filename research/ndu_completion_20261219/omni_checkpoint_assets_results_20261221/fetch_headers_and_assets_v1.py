from pathlib import Path
import urllib.request,json,hashlib,struct,math,time,traceback,os
PINS=json.loads("{\"main_revision\":\"2233ee1ae2aa2b63e00466197afdeea0ca9e0901\",\"sense_revision\":\"b89267fa807589e4cdafce084da4ed022326d062\",\"assets\":[{\"repo\":\"lijiang/Omni-Diffusion\",\"revision\":\"2233ee1ae2aa2b63e00466197afdeea0ca9e0901\",\"name\":\"added_tokens.json\",\"size\":693577,\"blob\":\"5145732bc23f2e47524ca24d06433ef3d33df75f\",\"lfs_sha256\":null},{\"repo\":\"lijiang/Omni-Diffusion\",\"revision\":\"2233ee1ae2aa2b63e00466197afdeea0ca9e0901\",\"name\":\"merges.txt\",\"size\":1671853,\"blob\":\"31349551d90c7606f325fe0f11bbb8bd5fa0d7c7\",\"lfs_sha256\":null},{\"repo\":\"lijiang/Omni-Diffusion\",\"revision\":\"2233ee1ae2aa2b63e00466197afdeea0ca9e0901\",\"name\":\"special_tokens_map.json\",\"size\":1164,\"blob\":\"b5c7f6d18e5254ea0a6d1c6bfb060cac41c39a90\",\"lfs_sha256\":null},{\"repo\":\"lijiang/Omni-Diffusion\",\"revision\":\"2233ee1ae2aa2b63e00466197afdeea0ca9e0901\",\"name\":\"tokenizer_config.json\",\"size\":4464119,\"blob\":\"b5d833068ab09a8632cddcab0110bcdf7363b518\",\"lfs_sha256\":null},{\"repo\":\"lijiang/Omni-Diffusion\",\"revision\":\"2233ee1ae2aa2b63e00466197afdeea0ca9e0901\",\"name\":\"vocab.json\",\"size\":3383407,\"blob\":\"6bce3a0a3866c4791a74d83d78f6824c3af64ec3\",\"lfs_sha256\":null},{\"repo\":\"FunAudioLLM/SenseVoiceSmall\",\"revision\":\"b89267fa807589e4cdafce084da4ed022326d062\",\"name\":\"am.mvn\",\"size\":11203,\"blob\":\"681910cd1ab6458b61474cdbf0d1ac5e810f7b0d\",\"lfs_sha256\":null},{\"repo\":\"FunAudioLLM/SenseVoiceSmall\",\"revision\":\"b89267fa807589e4cdafce084da4ed022326d062\",\"name\":\"chn_jpn_yue_eng_ko_spectok.bpe.model\",\"size\":377341,\"blob\":\"72734d2b95d9bf34a2df2018846cf87edac3332d\",\"lfs_sha256\":\"aa87f86064c3730d799ddf7af3c04659151102cba548bce325cf06ba4da4e6a8\"},{\"repo\":\"FunAudioLLM/SenseVoiceSmall\",\"revision\":\"b89267fa807589e4cdafce084da4ed022326d062\",\"name\":\"config.yaml\",\"size\":1855,\"blob\":\"26bb9d3d20a09ff389c1ddb24865771d2312fc0f\",\"lfs_sha256\":null},{\"repo\":\"FunAudioLLM/SenseVoiceSmall\",\"revision\":\"b89267fa807589e4cdafce084da4ed022326d062\",\"name\":\"configuration.json\",\"size\":396,\"blob\":\"264d8171d2d6bfebf3c48d04bd325b34d9be1d9a\",\"lfs_sha256\":null},{\"repo\":\"FunAudioLLM/SenseVoiceSmall\",\"revision\":\"b89267fa807589e4cdafce084da4ed022326d062\",\"name\":\"example/en.mp3\",\"size\":57441,\"blob\":\"325005e60db535f24f5b3d9504b209704031bdb4\",\"lfs_sha256\":null}],\"shards\":[{\"name\":\"model-00001-of-00004.safetensors\",\"size\":4992396112,\"sha256\":\"8b35dfdb5e496fd487d09b57b993bfd42726f8883d8b248c72a9c3e4aa623089\"},{\"name\":\"model-00002-of-00004.safetensors\",\"size\":4991481280,\"sha256\":\"87ad192520ebda1eb404f566dea689c95d2e3aa52ea7d1bef508419f2a829e18\"},{\"name\":\"model-00003-of-00004.safetensors\",\"size\":4828352366,\"sha256\":\"cf26b729c709cfe7d4937b9f8361c079708e8a1bfe8ffa71e85e34e814382b49\"},{\"name\":\"model-00004-of-00004.safetensors\",\"size\":1263460480,\"sha256\":\"c1110575f31d68d39ddd890f3935971a2c76d8add5e112b2aad9098d34090d43\"}],\"index_path\":\"/home/qian-qi/.cache/ndu-omni-dependency-metadata-282018167c22-v1/model.safetensors.index.json\",\"index_sha256\":\"a04311ad0020b0fcd0f25de48abb2e992e8374ab995282c0be4cec28ea04e0cd\"}")
ROOT=Path("/home/qian-qi/.cache/ndu-omni-checkpoint-assets-282018167c22-v1")
ROOT.mkdir()
started=time.monotonic()
record=dict(schema="hepta.omni.checkpoint-asset-acquisition.v1",passed=False,pins=PINS,
            checkpoint_tensor_bytes_downloaded=0,model_imports=0,model_executions=0,requests=[])
def save(name,raw):
    p=ROOT/name;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def fetch(url,expected_size,range_pair=None,total=None):
    h={"User-Agent":"Hepta-Research-Source-Review/1.0"}
    if range_pair is not None:h["Range"]="bytes=%d-%d"%range_pair
    item=dict(url=url,expected_bytes=expected_size,range=range_pair)
    record["requests"].append(item)
    with urllib.request.urlopen(urllib.request.Request(url,headers=h),timeout=60) as response:
        item["status"]=response.status;item["content_range"]=response.headers.get("Content-Range")
        if range_pair is not None:
            wanted="bytes %d-%d/%d"%(range_pair[0],range_pair[1],total)
            if response.status!=206 or item["content_range"]!=wanted:
                raise ValueError("Range was not honored; no response body read")
        raw=response.read(expected_size+1)
    if len(raw)!=expected_size:raise ValueError("Exact bounded response length changed")
    item["returned_bytes"]=len(raw)
    return raw
code=1
try:
    index_raw=Path(PINS["index_path"]).read_bytes()
    if hashlib.sha256(index_raw).hexdigest()!=PINS["index_sha256"]:raise ValueError("Index identity changed")
    index=json.loads(index_raw)["weight_map"]
    record["assets"]={}
    for a in PINS["assets"]:
        url="https://huggingface.co/"+a["repo"]+"/resolve/"+a["revision"]+"/"+a["name"]
        raw=fetch(url,a["size"])
        if a["lfs_sha256"]:
            if hashlib.sha256(raw).hexdigest()!=a["lfs_sha256"]:raise ValueError("LFS asset identity changed")
        elif hashlib.sha1(b"blob "+str(len(raw)).encode()+bytes([0])+raw).hexdigest()!=a["blob"]:
            raise ValueError("Git asset identity changed")
        group="main" if a["repo"]=="lijiang/Omni-Diffusion" else "sensevoice"
        record["assets"][group+"/"+a["name"]]=save(group+"/"+a["name"],raw)
    tensors={};record["headers"]={}
    widths={"BF16":2,"F16":2,"F32":4,"F64":8,"I64":8,"I32":4,"I16":2,"I8":1,"U8":1,"BOOL":1}
    for shard in PINS["shards"]:
        url="https://huggingface.co/lijiang/Omni-Diffusion/resolve/"+PINS["main_revision"]+"/"+shard["name"]
        prefix=fetch(url,8,(0,7),shard["size"])
        length=struct.unpack("<Q",prefix)[0]
        if not 1<=length<=2097152:raise ValueError("Unexpected bounded safetensors header length")
        raw=fetch(url,length,(8,7+length),shard["size"])
        header=json.loads(raw);maxend=0;count=0
        for name,t in header.items():
            if name=="__metadata__":continue
            if name in tensors or index.get(name)!=shard["name"]:raise ValueError("Header/index key mismatch")
            shape=t["shape"];a,b=t["data_offsets"]
            if not all(type(n)is int and n>=0 for n in shape) or not 0<=a<=b<=shard["size"]-8-length:
                raise ValueError("Invalid shape or data offsets")
            if t["dtype"] not in widths or math.prod(shape)*widths[t["dtype"]]!=b-a:
                raise ValueError("Shape/dtype byte-size mismatch")
            tensors[name]=dict(shard=shard["name"],**t);maxend=max(maxend,b);count+=1
        if 8+length+maxend!=shard["size"]:raise ValueError("Header does not account for exact shard length")
        binding=save("headers/"+shard["name"]+".header",prefix+raw)
        record["headers"][shard["name"]]=dict(**binding,tensors=count,full_shard_sha256_not_verified=True)
    if set(tensors)!=set(index):raise ValueError("Not all checkpoint keys covered")
    save("TENSOR_HEADERS.json",(json.dumps(tensors,sort_keys=True,indent=2)+"\n").encode())
    audio={k:v for k,v in tensors.items() if "audio" in k}
    selected_keys={k:v for k,v in audio.items() if any(q in k for q in ("ctc.","embed.weight","audio_projection"))}
    record.update(tensor_keys=len(tensors),parameter_elements=sum(math.prod(v["shape"]) for v in tensors.values()),
        audio_tensor_keys=len(audio),audio_relevant_shapes=selected_keys,
        full_checkpoint_lfs_sha256_verified=False,passed=True)
    code=0
except BaseException:
    record["failure"]=traceback.format_exc()
finally:
    record["elapsed_seconds"]=time.monotonic()-started
    record["actual_exit_requires_H_terminal"]=True
    save("RESULT.json",(json.dumps(record,sort_keys=True,indent=2)+"\n").encode())
    files={p.relative_to(ROOT).as_posix():dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
           for p in sorted(ROOT.rglob("*")) if p.is_file()}
    save("MANIFEST.json",(json.dumps(files,sort_keys=True,indent=2)+"\n").encode())
print(json.dumps(record,sort_keys=True))
raise SystemExit(code)
