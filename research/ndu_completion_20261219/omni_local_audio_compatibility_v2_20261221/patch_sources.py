"""Create a source-only Omni compatibility candidate; never import model code."""
import argparse
import ast
import difflib
import hashlib
import json
from pathlib import Path

ORIGINAL = {
    "modeling_dream.py": "15c22524abbb2d24b288663c6c271d67e70323fdeb7844678e95c6bd9136ef21",
    "modeling_sensevoice.py": "86e425842b621c8dc7e468fa862df7d502af23bd02d06f0ec0e06ce9212cf934",
}
AUDIO_ASSETS = {
    "config.yaml": {
        "bytes": 1855,
        "sha256": "f71e239ba36705564b5bf2d2ffd07eece07b8e3f2bbf6d2c99d8df856339ac19"
    },
    "chn_jpn_yue_eng_ko_spectok.bpe.model": {
        "bytes": 377341,
        "sha256": "aa87f86064c3730d799ddf7af3c04659151102cba548bce325cf06ba4da4e6a8"
    },
    "am.mvn": {
        "bytes": 11203,
        "sha256": "29b3c740a2c0cfc6b308126d31d7f265fa2be74f3bb095cd2f143ea970896ae5"
    }
}

DREAM_LOAD_BODY = '''        requested_loading_info = kwargs.pop("output_loading_info", False)
        if ignore_mismatched_sizes:
            raise ValueError("NDU compatibility load requires all checkpoint shapes to match")
        loaded = super().from_pretrained(
            pretrained_model_name_or_path,
            *model_args,
            config=config,
            cache_dir=cache_dir,
            ignore_mismatched_sizes=False,
            force_download=force_download,
            local_files_only=local_files_only,
            token=token,
            revision=revision,
            use_safetensors=use_safetensors,
            weights_only=weights_only,
            output_loading_info=True,
            **kwargs,
        )
        if not isinstance(loaded, tuple) or len(loaded) != 2:
            raise TypeError("The pinned Transformers loader did not return loading information")
        _model, loading_info = loaded
        required = ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")
        if not isinstance(loading_info, dict) or any(k not in loading_info for k in required):
            raise ValueError("Incomplete checkpoint loading information")
        if any(loading_info[k] for k in required):
            raise ValueError("Incomplete or incompatible checkpoint load: " + repr(loading_info))
        _model.ndu_loading_info = loading_info
        _model.generation_config = DreamGenerationConfig.from_pretrained(
            pretrained_model_name_or_path,
            cache_dir=cache_dir,
            force_download=force_download,
            resume_download=kwargs.get("resume_download", None),
            proxies=kwargs.get("proxies", None),
            local_files_only=local_files_only,
            token=token,
            revision=revision,
            subfolder=kwargs.get("subfolder", ""),
            _from_auto=kwargs.get("_from_auto", False),
            _from_pipeline=kwargs.get("_from_pipeline", None),
        )
        return (_model, loading_info) if requested_loading_info else _model
'''

AUDIO_INIT = '''    def __init__(self, model_dir=None):
        super().__init__()
        import hashlib
        from pathlib import Path
        from omegaconf import OmegaConf

        if model_dir is None:
            raise ValueError("config.ndu_audio_assets_dir must name the fixed local audio assets")
        root = Path(model_dir).expanduser().resolve(strict=True)
        if not root.is_dir():
            raise ValueError("The audio assets path is not a directory")
        names = ("config.yaml", "chn_jpn_yue_eng_ko_spectok.bpe.model", "am.mvn")
        assets = {name: root / name for name in names}
        if any(not path.is_file() or path.stat().st_size == 0 for path in assets.values()):
            raise FileNotFoundError("Real config, SentencePiece and CMVN assets are required")
        expected = AUDIO_ASSETS_PLACEHOLDER
        raw_assets = {name: path.read_bytes() for name, path in assets.items()}
        actual = {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                  for name, raw in raw_assets.items()}
        if actual != expected:
            raise ValueError("Local audio assets differ from the fixed revision")
        raw_config = raw_assets["config.yaml"]
        kwargs = OmegaConf.to_container(OmegaConf.create(raw_config.decode("utf-8")), resolve=True)
        if not isinstance(kwargs, dict):
            raise ValueError("Expected a mapping in fixed SenseVoice config")
        kwargs["tokenizer_conf"]["bpemodel"] = str(assets[names[1]])
        kwargs["frontend_conf"]["cmvn_file"] = str(assets["am.mvn"])
        kwargs.update(init_param=None, trust_remote_code=False, device="cpu", model_path=str(root))
        self.ndu_audio_assets = actual
        self.model, self.kwargs = self.build_model(**kwargs)
'''.replace("AUDIO_ASSETS_PLACEHOLDER", repr(AUDIO_ASSETS))

BUILD_GUARD = '''        if not isinstance(kwargs.get("model_conf"), dict):
            raise ValueError("An explicit local model_conf is required; hub download is disabled")
        if kwargs.get("trust_remote_code", False) or kwargs.get("init_param") is not None:
            raise ValueError("Only the main HF checkpoint may populate the audio parameters")
        if kwargs.get("model") != "SenseVoiceSmall" or kwargs.get("encoder") != "SenseVoiceEncoderSmall":
            raise ValueError("The fixed audio model/encoder classes are required")
        if tables.encoder_classes.get("SenseVoiceEncoderSmall") is not SenseVoiceEncoderSmall:
            raise ValueError("The registered encoder differs from the reviewed local class")
        kwargs["device"] = "cpu"  # Placement is subsequently owned by the HF loader.
'''

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Patch anchor is not unique: " + old[:80])
    return source.replace(old, new, 1)

def method(source, class_name, method_name):
    tree = ast.parse(source)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name)
    node = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == method_name)
    lines = source.splitlines(keepends=True)
    return "".join(lines[node.lineno - 1:node.end_lineno])

def patch_dream(source):
    old = method(source, "DreamPreTrainedModel", "from_pretrained")
    header = old.split("        _ = None\n", 1)[0]
    if header == old:
        raise ValueError("Original loading body differs")
    source = once(source, old, header + DREAM_LOAD_BODY)
    source = once(source, "\nimport deepspeed\n", "\n")
    source = once(source, "                layer_outputs = deepspeed.checkpointing.checkpoint(\n",
                  "                import deepspeed\n                layer_outputs = deepspeed.checkpointing.checkpoint(\n")
    source = once(source, "        self.audio_model = AudioEncoder()\n",
                  '        self.audio_model = AudioEncoder(model_dir=getattr(config, "ndu_audio_assets_dir", None))\n')
    return source

def patch_audio(source):
    old = method(source, "AudioEncoder", "__init__")
    source = once(source, old, AUDIO_INIT)
    source = once(source, "        masks = sequence_mask(ilens, dtype=torch.bfloat16, device=ilens.device)[:, None, :]\n",
                  "        masks = sequence_mask(ilens, dtype=xs_pad.dtype, device=xs_pad.device)[:, None, :]\n")
    source = once(source, "        feats_pad = feats_pad.to(torch.bfloat16)\n",
                  '        reference = self.model.embed.weight\n'
                  '        if reference.device.type == "meta":\n'
                  '            raise RuntimeError("Audio parameters have not been materialized")\n'
                  '        feats_pad = feats_pad.to(device=reference.device, dtype=reference.dtype)\n'
                  '        feats_lens = feats_lens.to(device=reference.device)\n'
                  '        call_kwargs = dict(self.kwargs, device=reference.device)\n')
    source = once(source, "            **self.kwargs,\n", "            **call_kwargs,\n")
    old = method(source, "AudioEncoder", "build_model")
    new = old
    for line in ("        import os\n", "        from funasr.download.download_model_from_hub import download_model\n",
                 "        from funasr.train_utils.set_all_random_seed import set_all_random_seed\n",
                 "        from funasr.train_utils.load_pretrained_model import load_pretrained_model\n",
                 "        import logging\n"):
        new = once(new, line, "")
    start = new.index('        assert "model" in kwargs\n')
    stop = new.index("        # build tokenizer\n", start)
    new = new[:start] + BUILD_GUARD + "\n" + new[stop:]
    new = once(new, '        assert model_class is not None, f\'{kwargs["model"]} is not registered\'\n',
               '        if model_class is not SenseVoiceSmall:\n'
               '            raise ValueError("The registered model differs from the reviewed local class")\n')
    start = new.index("        # init_param\n")
    stop = new.index('        if not kwargs.get("disable_log", True):\n', start)
    new = new[:start] + "        # Weights, dtype and placement are owned by the main HF checkpoint loader.\n\n" + new[stop:]
    return once(source, old, new)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    before = {n:(a.source/n).read_bytes() for n in ORIGINAL}
    if any(sha(before[n]) != h for n,h in ORIGINAL.items()):
        raise ValueError("Original source SHA256 mismatch")
    after = {"modeling_dream.py":patch_dream(before["modeling_dream.py"].decode()).encode(),
             "modeling_sensevoice.py":patch_audio(before["modeling_sensevoice.py"].decode()).encode()}
    for n,b in after.items():
        ast.parse(b.decode(),filename=n)
    a.output.mkdir(parents=True, exist_ok=False)
    for n,b in after.items():
        with (a.output/n).open("xb") as f:
            f.write(b)
    diff = "".join("".join(difflib.unified_diff(before[n].decode().splitlines(keepends=True),
                   after[n].decode().splitlines(keepends=True),fromfile="a/"+n,tofile="b/"+n))
                   for n in ORIGINAL)
    with (a.output/"PATCH.diff").open("x",encoding="utf-8") as f:
        f.write(diff)
    if before != {n:(a.source/n).read_bytes() for n in ORIGINAL}:
        raise ValueError("Original source changed during patch preparation")
    result = {"schema":"hepta.omni.local-audio-compatibility.source-candidate.v2",
              "hf_revision":"2233ee1ae2aa2b63e00466197afdeea0ca9e0901",
              "sensevoice_revision":"b89267fa807589e4cdafce084da4ed022326d062",
              "expected_audio_assets":AUDIO_ASSETS,
              "extends_source_candidate_v1_sha256":"110c82e4d15f63ff4b9765976329b5f536fcf256ac7ecda0bc925b04172170fc",
              "original":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in before.items()},
              "candidate":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in after.items()},
              "patch_sha256":sha(diff.encode()),"ast_files":2,
              "model_code_imported":False,"model_or_tensor_executed":False,
              "downloaded_or_installed":False,"original_source_unchanged":True}
    with (a.output/"SOURCE_BINDINGS.json").open("x",encoding="utf-8") as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write("\n")
    print(json.dumps(result,sort_keys=True))
if __name__ == "__main__":
    main()
