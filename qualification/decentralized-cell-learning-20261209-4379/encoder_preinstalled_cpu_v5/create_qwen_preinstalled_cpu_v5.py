from pathlib import Path
import hashlib
import json
import runpy

root = Path(__file__).resolve().parent
raw = (root / 'qwen_profile_restore_v4.py').read_bytes()
assert hashlib.sha256(raw).hexdigest() == '00e530a0775c7bc0d288be5e138cb53028eafadf75140728db6554fc6ccfac55'
v4 = json.loads((root / 'qwen_managed_v4/RESULT_FROM_STDOUT.json').read_text())
assert v4['verified_asset_count'] == 9 and v4['dependencies_actual']['torch'] == '2.11.0+cpu'
assert v4['error'] == 'T4 task lacks CUDA; no CPU substitution' and v4['model_loads'] == 0
s = raw.decode().replace('preinstalled-provider-v4', 'preinstalled-provider-cpu-v5')
s = s.replace('hepta-qwen-managed-profile-v4-', 'hepta-qwen-managed-profile-cpu-v5-')
s = s.replace('hepta.objective-qwen-managed-profile-restore.v4', 'hepta.objective-qwen-managed-profile-restore.cpu-v5')
s = s.replace('preinstalled managed V4 environment', 'preinstalled managed CPU V5 environment')
s = s.replace('hepta.objective-qwen-backend.preinstalled-v4', 'hepta.objective-qwen-backend.preinstalled-cpu-v5')
s = s.replace('fixture.objective-qwen.preinstalled-v4', 'fixture.objective-qwen.preinstalled-cpu-v5')
s = s.replace('"generation": 4, "encoder_digest": encoder_digest', '"generation": 5, "encoder_digest": encoder_digest')
s = s.replace('actual model dtype/attention differs from V4 policy', 'actual model dtype/attention differs from CPU V5 policy')
start = s.index('        if not torch.cuda.is_available():')
end = s.index('        record("RUNTIME.json", result)', start)
s = s[:start] + '''        if torch.__version__ != "2.11.0+cpu" or torch.version.cuda is not None or torch.cuda.is_available():
            raise RuntimeError("explicit CPU V5 task requires exact CPU-only torch; no device fallback")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        torch.manual_seed(4379)
        result["resources"].update(device="cpu", cuda=None, torch_threads=torch.get_num_threads(), torch_interop=torch.get_num_interop_threads(),
                                  deterministic=torch.are_deterministic_algorithms_enabled(), machine=platform.machine(), processor=platform.processor())
        if result["resources"]["torch_threads"] != 1 or result["resources"]["torch_interop"] != 1:
            raise RuntimeError("CPU V5 single-thread execution binding")
''' + s[end:]
s = s.replace('        torch.backends.cuda.matmul.allow_tf32 = False\n        torch.backends.cudnn.allow_tf32 = False\n', '')
s = s.replace('        torch.cuda.synchronize()\n', '')
s = s.replace('.eval().to("cuda")', '.eval().to("cpu")')
s = s.replace('device="cuda"', 'device="cpu"')
s = s.replace('        if next(model.parameters()).dtype != torch.float32 or model.config._attn_implementation != "eager":', '''        if any(p.device.type != "cpu" or p.dtype != torch.float32 or p.requires_grad for p in model.parameters()):
            raise RuntimeError("explicit CPU V5 model execution identity")
        if model.config._attn_implementation != "eager":''')
s = s.replace('"dtype": "float32", "attention": "eager", "tf32": False, "max_prompt_tokens": 512,', '''"dtype": "float32", "attention": "eager", "tf32": False, "max_prompt_tokens": 512,
            "torch_threads": 1, "torch_interop_threads": 1, "deterministic_algorithms": True, "seed": 4379,
            "machine": platform.machine(), "processor": platform.processor(),''')
s = s.replace('        result["forward_completed"] += 1', '''        result["forward_completed"] += 1
        result["forward_device"] = "cpu"''')
assert s.count('model.model(input_ids=') == 1 and 'device="cuda"' not in s
assert 'pip' not in s and 'urllib' not in s and 'subprocess' not in s
compile(s, 'qwen_profile_restore_v5.py', 'exec')
out = root / 'qwen_profile_restore_v5.py'
with out.open('x') as stream:
    stream.write(s)
m = runpy.run_path(str(out))
old = runpy.run_path(str(root / 'qwen_profile_restore_v4.py'))
for key in ['ASSETS', 'REPOSITORY', 'REVISION', 'MODEL_SOURCE', 'EXACT_HF_METADATA', 'PACKAGES', 'INPUT_PROFILE', 'OUTPUT_PROFILE']:
    assert old[key] == m[key]
assert old['fixture']() == m['fixture']() and len(m['fixture']()) == 739
freeze = {'schema': 'hepta.preinstalled-qwen-exact-cpu-profile-freeze.v5',
          'source_bytes': len(out.read_bytes()), 'source_sha256': hashlib.sha256(out.read_bytes()).hexdigest(),
          'previous_failed_source_sha256': hashlib.sha256(raw).hexdigest(), 'previous_verified_assets': 9,
          'run_contract': 'one explicit CPU-only new profile fixture, not a T4 substitution or historical backend recovery',
          'provider': 'kaggle', 'account': 'tomas', 'accelerator': 'cpu', 'internet': False,
          'request_id': 'hepta-objective-qwen-preinstalled-cpu-4379-v5', 'maximum_forwards': 1,
          'dependencies': dict(m['PACKAGES'], torch='2.11.0+cpu', python='3.13.18'),
          'fixture_bytes': len(m['fixture']()), 'fixture_sha256': hashlib.sha256(m['fixture']()).hexdigest(),
          'input_profile': m['INPUT_PROFILE'], 'output_profile': m['OUTPUT_PROFILE'],
          'assets': m['ASSETS'], 'source_is_authenticated_agentd': False, 'new_user_episodes': 0,
          'calibration_or_training': False, 'shared_encoder_owner_driver_registered': False}
with (root / 'QWEN_MANAGED_SOURCE_FREEZE_V5.json').open('x') as stream:
    json.dump(freeze, stream, indent=2)
    stream.write('\n')
print(freeze['source_bytes'], freeze['source_sha256'], freeze['fixture_sha256'])
