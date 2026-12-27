import importlib, importlib.metadata, json, platform, time, traceback
started=time.monotonic()
report={"kind":"read_only_dependency_preflight","python":platform.python_version(),"executed_model_forward":False,"loaded_model_weights":False,"modules":{}}
for name in ("numpy","torch","transformers","safetensors","tokenizers"):
    try:
        module=importlib.import_module(name)
        report["modules"][name]={"ok":True,"version":str(getattr(module,"__version__",importlib.metadata.version(name)))}
    except Exception as exc:
        report["modules"][name]={"ok":False,"error":repr(exc),"traceback":traceback.format_exc()}
try:
    import torch
    torch.set_num_threads(1)
    from transformers import GPTNeoXConfig,GPTNeoXForCausalLM
    from safetensors.torch import load_file
    report["required_api_imports"]=True
    report["original_loader_transformers_pin_matches"]=report["modules"]["transformers"]["version"]=="4.57.3"
    report["torch_build"]={"version":torch.__version__,"hip":torch.version.hip,"cuda":torch.version.cuda}
except Exception as exc:
    report["required_api_imports"]=False
    report["required_api_error"]=repr(exc)
    report["required_api_traceback"]=traceback.format_exc()
report["wall_seconds"]=time.monotonic()-started
print(json.dumps(report,sort_keys=True,indent=2))

