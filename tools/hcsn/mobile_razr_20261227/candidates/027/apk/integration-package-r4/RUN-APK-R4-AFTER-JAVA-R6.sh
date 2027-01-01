#!/usr/bin/env bash
set -euo pipefail

# Run only after the original r6 Java/class gate job has completed.
# No Java overlay/native rebuild, phone, ADB, signing, installation or Git refs.
# The frozen package027.py performs the unsigned APK build and original gates.
razr_release_root=${1:?absolute remote release directory required}
case "$razr_release_root" in /*) ;; *) exit 64 ;; esac
razr_apk_source="$razr_release_root/continuation028-apk-source-r4/package027.py"
razr_apk_inputs="$razr_release_root/continuation028-apk-inputs-r4.json"
razr_apk_output="$razr_release_root/continuation028-apk-build-r4"
razr_apk_logs="$razr_release_root/continuation028-apk-r4-driver-logs"
mkdir -m 700 "$razr_apk_logs"

python3 -I -B - "$razr_release_root" <<'PY' >"$razr_apk_logs/precondition.stdout" 2>"$razr_apk_logs/precondition.stderr"
import hashlib, json, pathlib, sys
root=pathlib.Path(sys.argv[1]).resolve(strict=True)
source=root/'continuation028-apk-source-r4/package027.py'
raw=source.read_bytes()
if (len(raw),hashlib.sha256(raw).hexdigest())!=(51687,'97672c7074204fa5611770465a1f1e850135bface105675409ae7694e7e89dab'):
 raise RuntimeError('exact frozen APK r4 source required')
for name in ('continuation028-apk-inputs-r4.json','continuation028-apk-build-r4'):
 if (root/name).exists(): raise RuntimeError('fresh output required: '+name)
overlay_path=root/'continuation028-java-build-r6/RESULT.json'
overlay_raw=overlay_path.read_bytes()
gate=json.loads((root/'continuation028-class-gate-r6/RESULT.json').read_bytes())
if (gate.get('schema')!='hepta.027-original-class-gate-build.v1' or gate.get('passed') is not True
    or gate.get('original_inputs_unchanged') is not True or gate.get('exemptions')!=[]):
 raise RuntimeError('actual original r6 ABI/accessor gate must finish successfully first')
bound=gate['overlay_result']
if (pathlib.Path(bound['path']).resolve(strict=True)!=overlay_path
    or bound['bytes']!=len(overlay_raw) or bound['sha256']!=hashlib.sha256(overlay_raw).hexdigest()):
 raise RuntimeError('early gate must bind the exact current r6 Java result')
if gate['packager']['sha256']!=hashlib.sha256(raw).hexdigest():
 raise RuntimeError('early gate used a different package source')
print(json.dumps({'original_r6_gate_passed':True,'exact_overlay_result_checked':True,
                  'unsigned_apk_build_not_started':True,'phone_operations':0}))
PY

python3 -I -B "$razr_apk_source" capture \
  --parent026-result /home/qq/hepta-razr-daf91a-20261231/release022/package026-candidate-r1/build-r1/BUILD-RESULT.json \
  --toolchain /home/qq/hepta-razr-final-e20-20261229/app-candidate018/inputs-r3.json \
  --legacy-builder018 /home/qq/hepta-razr-final-e20-20261229/app-candidate018/build_candidate018-r2.py \
  --overlay-result "$razr_release_root/continuation028-java-build-r6/RESULT.json" \
  --native-complete "$razr_release_root/continuation028-native-api31-build-r1/BUILD-COMPLETE.json" \
  --prepared-payloads "$razr_release_root/continuation028-htp-artifact-inputs-r1/artifact-bundle/PACKAGING-INPUTS.json" \
  --zipalign-page-kib 4 --out "$razr_apk_inputs" \
  >"$razr_apk_logs/capture.stdout" 2>"$razr_apk_logs/capture.stderr"

razr_apk_input_sha=$(python3 -I -B - "$razr_apk_inputs" <<'PY'
import hashlib,pathlib,sys
print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())
PY
)
python3 -I -B "$razr_apk_source" build \
  --inputs "$razr_apk_inputs" --inputs-sha256 "$razr_apk_input_sha" \
  --out "$razr_apk_output" \
  >"$razr_apk_logs/build.stdout" 2>"$razr_apk_logs/build.stderr"

python3 -I -B - "$razr_apk_output/BUILD-RESULT.json" <<'PY'
import hashlib,json,pathlib,sys
path=pathlib.Path(sys.argv[1]);raw=path.read_bytes();value=json.loads(raw)
print(json.dumps({'passed':value['passed'],'unsigned_apk_built':value['unsigned_apk_built'],
                  'result':{'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},
                  'signed':False,'phone_operations':0,'business_success_claimed':False},sort_keys=True))
PY
