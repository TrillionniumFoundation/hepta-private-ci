#!/usr/bin/env python3
"""Create only the explicit v2 retire-and-drain one-use diagnostic selector. No phone or task access."""
import argparse, hashlib, json, pathlib, re
def need(value, text):
    if not value: raise ValueError(text)
p=argparse.ArgumentParser()
p.add_argument("--owner-sha256",required=True)
p.add_argument("--package-name",required=True)
p.add_argument("--runtime-generation",required=True)
p.add_argument("--runtime-config-sha256",required=True)
p.add_argument("--actual-signed-apk-sha256",required=True)
p.add_argument("--nonce",required=True)
p.add_argument("--mode",required=True,choices=["probe","shadow"])
p.add_argument("--cancel-mode",required=True,choices=["retire-and-drain"])
p.add_argument("--provider",required=True,choices=["qnn-htp-private-2.37-retire-drain"])
p.add_argument("--provider-profile",required=True,choices=["hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-diagnostic"])
p.add_argument("--native-receipt-schema",required=True,choices=["hepta.hcsn-qnn-native-retire-drain.v1"])
p.add_argument("--native-library-sha256",required=True,choices=["05cec491f47f9ea0b40090825d9560ce8dd1ac8ecb1d8176593d54356955a922"])
p.add_argument("--created-elapsed-ms",type=int,required=True)
p.add_argument("--expires-elapsed-ms",type=int,required=True)
p.add_argument("--output",required=True)
a=p.parse_args()
for value in (a.owner_sha256,a.runtime_config_sha256,a.actual_signed_apk_sha256):
    need(re.fullmatch("[0-9a-f]{64}",value),"exact actual SHA256 values required")
need(re.fullmatch("[0-9a-f]{32}",a.nonce),"fresh explicit 32-character lower-case nonce required")
need(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+",a.package_name),"exact target package required")
need(re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",a.runtime_generation),"actual original runtime generation required")
need(a.created_elapsed_ms>=0 and 0<a.expires_elapsed_ms-a.created_elapsed_ms<=120000,
     "explicit phone CLOCK_BOOTTIME interval of at most 120 seconds required")
obj={"schema":"hepta.hcsn-qnn-app-diagnostic-selector.v2",
     "owner_sha256":a.owner_sha256,"package_name":a.package_name,
     "runtime_generation":a.runtime_generation,"runtime_config_sha256":a.runtime_config_sha256,
     "nonce":a.nonce,"mode":a.mode,"cancel_mode":a.cancel_mode,"provider":a.provider,
     "provider_profile":a.provider_profile,"native_receipt_schema":a.native_receipt_schema,
     "native_library_sha256":a.native_library_sha256,"expected_app_apk_sha256":a.actual_signed_apk_sha256,
     "created_elapsed_ms":a.created_elapsed_ms,"expires_elapsed_ms":a.expires_elapsed_ms,
     "model_sha256":"cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced",
     "edit_epoch":1,"selected_for_business":False,"grants_action_authority":False}
raw=json.dumps(obj,ensure_ascii=True,separators=(",",":")).encode("utf-8")
out=pathlib.Path(a.output)
need(out.is_absolute() and out.resolve()==out and not out.exists(),"new exact HOST output directory required")
out.mkdir(mode=0o700,parents=False)
name=a.owner_sha256+".selector.json"
with (out/name).open("xb") as f: f.write(raw)
plan={"schema":"hepta.hcsn-npu-one-use-optin-plan.v2","pass":True,
      "path":str(out/name),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
      "application_private_relative_path":"files/hcsn-npu-app-diagnostic-v2/"+name,
      "one_use_claim_relative_path":"files/hcsn-npu-app-selector-claims-v1/"+a.nonce+".json",
      "actual_task_id_and_deadline_bound_by_original_app_witness_after_start":True,
      "mode":a.mode,"cancel_mode":a.cancel_mode,"provider":a.provider,"provider_profile":a.provider_profile,
      "native_receipt_schema":a.native_receipt_schema,"native_library_sha256":a.native_library_sha256,
      "deadline_guarantees_call_return":False,"signal_abort_enabled":False,
      "selected_for_business":False,"grants_action_authority":False,
      "task_created":False,"phone_operations":0,
      "operator_requirement":"Copy only this opt-in file through the existing authorized private-file path before the single reviewed Start. Do not race-inject a random task ID. An expired or consumed selector refuses NPU admission; remove the selector only after the original task and native handle are known clean. Retain the one-use claim and evidence. Never replay Start to repair a failed diagnostic.",
      "actual_app_namespace_or_signal_qualification":False}
with (out/"OPT-IN-PLAN.json").open("x",encoding="utf-8") as f: json.dump(plan,f,sort_keys=True,indent=2);f.write("\n")
print(json.dumps(plan,sort_keys=True))
