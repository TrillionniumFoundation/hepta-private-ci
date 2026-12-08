"""Frozen CPU encoder -> real native Observation -> raw risk -> cold persistence.
A transport success never substitutes for report.status == COMPLETED.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import time
import traceback

PIN = "fb3c274b5483d8a39db53cae2a701a1aef97390eeffb26c03a0700a5ef8f9747"
READOUTS = ["4b38c4049243bb06de152fbdda22f5b6b75052096ec8c68e29e0395f892d8678",
            "cb5a129a98744e673a26778e698d0ee606a43cb507e69491fcefe7840263f3b9"]
DEPENDENCIES = {"torch":"2.11.0+cpu", "transformers":"4.57.3", "numpy":"2.1.3",
                "tokenizers":"0.22.2", "safetensors":"0.8.0"}
def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()
def write(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2)+"\n")
def command(root, label, args, *, env=None, cwd=None, timeout=600, allow_failure=False):
    started = time.perf_counter()
    try:
        run = subprocess.run(list(map(str,args)), env=env, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        for stream in ("stdout", "stderr"):
            partial = getattr(error, stream) or b""
            (root/(label+"."+stream)).write_bytes(partial if isinstance(partial, bytes) else partial.encode())
        write(root/(label+".command.json"), dict(args=list(map(str,args)),timed_out=True,
              timeout_seconds=timeout,wall_seconds=time.perf_counter()-started))
        raise
    (root/(label+".stdout")).write_text(run.stdout)
    (root/(label+".stderr")).write_text(run.stderr)
    write(root/(label+".command.json"), dict(args=list(map(str,args)),returncode=run.returncode,wall_seconds=time.perf_counter()-started))
    print(json.dumps(dict(stage=label,exit=run.returncode,wall_seconds=time.perf_counter()-started)), flush=True)
    if run.returncode and not allow_failure:
        raise RuntimeError(label+" failed; exact logs retained")
    return run
def prepare_assets(root, historical):
    from huggingface_hub import hf_hub_download
    original = json.loads((historical/"live-transport-v2/original-live-attempt/assets.json").read_text())
    started, copied, downloads, cached = time.perf_counter(), 0, 0, 0
    for model in original["models"]:
        key = "qwen" if model["repo_id"]=="Qwen/Qwen3-0.6B" else "smol"
        target = root/"assets"/key
        target.mkdir(parents=True,exist_ok=True)
        model["directory"] = str(target)
        for entry in model["files"]:
            if entry["status"]=="OPTIONAL_404":
                continue
            destination = target/entry["filename"]
            if destination.exists():
                if destination.stat().st_size!=entry["bytes"] or sha(destination)!=entry["sha256"]:
                    raise ValueError("existing materialized asset differs: "+key+"/"+entry["filename"])
                cached += 1
                copied += destination.stat().st_size
                continue
            kwargs=dict(repo_id=model["repo_id"],filename=entry["filename"],revision=model["revision"],token=False)
            try:
                source = hf_hub_download(**kwargs,local_files_only=True)
                cached += 1
            except Exception:
                source = hf_hub_download(**kwargs)
                downloads += 1
            destination = target/entry["filename"]
            shutil.copyfile(source,destination)
            if destination.stat().st_size!=entry["bytes"] or sha(destination)!=entry["sha256"]:
                raise ValueError("original pinned model asset differs: "+key+"/"+entry["filename"])
            copied += destination.stat().st_size
    manifest = root/"assets-manifest.json"
    write(manifest,original)
    cost=dict(wall_seconds=time.perf_counter()-started,materialized_file_bytes=copied,
              hf_download_requests=downloads,hf_local_cache_hits=cached,
              note="materialized bytes are not a measurement of physical network traffic")
    write(root/"asset-preparation-cost.json",cost)
    return manifest, cost
def run_stage(root, payload, output):
    started = time.perf_counter()
    result=dict(schema="hepta.real-encoder-cloud-result.v1",status="STARTED",scope="engineering continuity only",
                python=sys.version,platform=platform.platform(),libc=platform.libc_ver(),model_updates=0,
                actor_programs_executed=0,adoption_calls=0)
    try:
        historical=payload/"historical"
        manifest, cost = prepare_assets(root,historical)
        result["asset_preparation"]=cost
        checkpoint=historical/"live-transport-v2/original-live-attempt/checkpoint.json"
        if sha(checkpoint)!=PIN:
            raise ValueError("original checkpoint pin differs")
        request=json.loads((historical/"live-transport-v2/original-live-attempt/request.json").read_text())
        request["request_id"]="hepta-real-encoder-043f-20261208-v1"
        write(root/"request.json",request)
        config=dict(python=sys.executable,project_root=str(historical/"live-transport-v2/original-live-attempt/package"),
            assets=str(manifest),assets_sha256=sha(manifest),checkpoint=str(checkpoint),checkpoint_sha256=PIN,
            source_manifest=str(historical/"original-SOURCE_MANIFEST.json"),
            source_manifest_sha256=sha(historical/"original-SOURCE_MANIFEST.json"),
            request=str(root/"request.json"),request_sha256=sha(root/"request.json"),
            readouts=READOUTS,output=str(root/"live-cold"))
        write(root/"host-config.json",config)
        import importlib.metadata
        actual={k:importlib.metadata.version(k) for k in DEPENDENCIES}
        if actual!=DEPENDENCIES:
            raise ValueError("frozen backend dependencies differ")
        result["dependencies"]=actual
        binary=payload/"bin/hepta-real-encoder-probe"
        binary.chmod(0o700)
        probe=command(root,"binary-compatibility",[binary],allow_failure=True)
        if "usage: probe live|cold config.json" not in probe.stderr:
            cargo=root/"rust-home/bin/cargo"
            env=dict(os.environ,CARGO_HOME=str(root/"rust-home"),RUSTUP_HOME=str(root/"rustup-home"),
                     TMPDIR=str(root/"tmp"),CARGO_TARGET_DIR=str(root/"cloud-native-target"))
            env["PATH"]=str(root/"rust-home/bin")+os.pathsep+env["PATH"]
            (root/"tmp").mkdir(exist_ok=True)
            import urllib.request
            url="https://static.rust-lang.org/rustup/dist/x86_64-unknown-linux-gnu/rustup-init"
            urllib.request.urlretrieve(url,root/"rustup-init")
            (root/"rustup-init").chmod(0o700)
            write(root/"rustup-installer.json",dict(url=url,sha256=sha(root/"rustup-init")))
            command(root,"rust-toolchain",[root/"rustup-init","-y","--no-modify-path","--profile","minimal","--default-toolchain","1.100.0"],env=env,timeout=300)
            command(root,"native-cloud-build",[cargo,"build","--release","--locked","--bin","hepta-real-encoder-probe"],cwd=payload/"native",env=env,timeout=300)
            command(root,"native-cloud-compiler",[root/"rust-home/bin/rustc","-Vv"],env=env)
            binary=root/"cloud-native-target/release/hepta-real-encoder-probe"
            result["native_build"]="same frozen source built in cloud due incompatible Rog ELF"
        else:
            result["native_build"]="original frozen Rog ELF executed directly"
        result["executed_binary_sha256"]=sha(binary)
        shutil.copyfile(binary,root/"executed-native")
        live=command(root,"native-live",[binary,"live",root/"host-config.json"],timeout=650)
        hot=json.loads(live.stdout)
        if hot.get("status")!="COMPLETED" or hot.get("new_forwards_in_this_process")!=2:
            raise ValueError("actual native live phase incomplete")
        before={str(p.relative_to(root/"live-cold/live-attempt")):sha(p) for p in (root/"live-cold/live-attempt").rglob("*") if p.is_file()}
        cold=command(root,"native-cold",[binary,"cold",root/"host-config.json",hot["completion_sha256"]],timeout=60)
        recovered=json.loads(cold.stdout)
        after={str(p.relative_to(root/"live-cold/live-attempt")):sha(p) for p in (root/"live-cold/live-attempt").rglob("*") if p.is_file()}
        if before!=after or recovered.get("new_forwards_in_this_process")!=0 or hot["models"]!=recovered["models"] or hot["source_sha256"]!=recovered["source_sha256"]:
            raise ValueError("independent process cold recovery changed source/model/score")
        result.update(status="COMPLETED",live=hot,cold=recovered,attempt_files_unchanged=True)
        write(root/"attempt-files-before-cold.json",before)
        write(root/"attempt-files-after-cold.json",after)
    except BaseException as error:
        result.update(status="FAILED",error=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
    finally:
        result["stage_wall_seconds"]=time.perf_counter()-started
        write(output/"encoder_result.json",result)
    return result
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("root");parser.add_argument("payload");parser.add_argument("output")
    args=parser.parse_args()
    root,payload,output=map(Path,(args.root,args.payload,args.output))
    report=run_stage(root,payload,output)
    print(json.dumps(dict(stage="scientific_finished",status=report["status"],error=report.get("error"))),flush=True)
if __name__=="__main__":
    main()
