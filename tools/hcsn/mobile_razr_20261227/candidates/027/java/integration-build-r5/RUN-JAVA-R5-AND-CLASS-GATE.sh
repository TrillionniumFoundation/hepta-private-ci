#!/usr/bin/env bash
set -euo pipefail

# Argument: the existing root-owned remote release directory, conventionally R.
# Upload the pinned tar and the two pinned APK source files before running this.
# This script uses no phone, ADB, signing, installing or Git-ref command.
razr_release_root=${1:?absolute remote release directory required}
case "$razr_release_root" in /*) ;; *) exit 64 ;; esac
razr_java_source="$razr_release_root/continuation028-java-r5-source"
razr_apk_source="$razr_release_root/continuation028-apk-source-r3"
razr_driver_logs="$razr_release_root/continuation028-java-r5-driver-logs"
mkdir -m 700 "$razr_driver_logs"

python3 -I -B - "$razr_release_root" <<'PY' >"$razr_driver_logs/verify-and-unpack.stdout" 2>"$razr_driver_logs/verify-and-unpack.stderr"
import hashlib, json, pathlib, sys, tarfile
root=pathlib.Path(sys.argv[1]).resolve(strict=True)
pins={
 'continuation028-java-r5-source.tar.xz':(94376,'c70ab59524d89053e10426dd60a033821d5a5bacbba5552d4213912f5fce61ec'),
 'continuation028-apk-source-r3/package027.py':(51687,'ebf6d82d224f7edd864fedc951dbe03ec9356ab422c17d6dcea282139057413a'),
 'continuation028-apk-source-r3/check_original_class_abi.py':(5153,'c79852b241523e1da7465d7e5294995ddcc9379d99b2a45b15b5d58bafd13645'),
}
for name,expected in pins.items():
 raw=(root/name).read_bytes()
 if (len(raw),hashlib.sha256(raw).hexdigest())!=expected:
  raise RuntimeError('frozen input differs: '+name)
dest=root/'continuation028-java-r5-source'
if dest.exists():
 raise RuntimeError('fresh isolated Java source directory required')
with tarfile.open(root/'continuation028-java-r5-source.tar.xz','r:xz') as archive:
 rows=archive.getmembers()
 if len(rows)!=26 or len({row.name for row in rows})!=26:
  raise RuntimeError('source member count differs')
 for row in rows:
  if not row.isfile() or row.name.startswith('/') or '..' in row.name.split('/') or '\\' in row.name:
   raise RuntimeError('ordinary source file required')
 dest.mkdir(mode=0o700)
 for row in rows:
  target=dest/row.name;target.parent.mkdir(parents=True,exist_ok=True)
  raw=archive.extractfile(row).read()
  with target.open('xb') as stream: stream.write(raw)
  if target.read_bytes()!=raw: raise RuntimeError('source output differs')
print(json.dumps({'pinned_inputs_checked':len(pins),'source_members':26,'phone_operations':0}))
PY

python3 -I -B "$razr_java_source/build_java_overlay.py" \
  --java-root "$razr_java_source/java" \
  --jar-026 /home/qq/hepta-razr-daf91a-20261231/release022/package026-candidate-r1/compiled-app.jar \
  --android-jar /home/qq/hepta-razr-final-e20-20261229/app-candidate013/deps/compiler/android.jar \
  --android-jar-sha256 d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a \
  --java /home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/jdk/bin/java \
  --out "$razr_release_root/continuation028-java-build-r5" \
  >"$razr_driver_logs/java.stdout" 2>"$razr_driver_logs/java.stderr"

python3 -I -B "$razr_apk_source/check_original_class_abi.py" \
  --packager "$razr_apk_source/package027.py" \
  --parent026-result /home/qq/hepta-razr-daf91a-20261231/release022/package026-candidate-r1/build-r1/BUILD-RESULT.json \
  --toolchain /home/qq/hepta-razr-final-e20-20261229/app-candidate018/inputs-r3.json \
  --legacy-builder018 /home/qq/hepta-razr-final-e20-20261229/app-candidate018/build_candidate018-r2.py \
  --overlay-result "$razr_release_root/continuation028-java-build-r5/RESULT.json" \
  --out "$razr_release_root/continuation028-class-gate-r5" \
  >"$razr_driver_logs/class-gate.stdout" 2>"$razr_driver_logs/class-gate.stderr"
