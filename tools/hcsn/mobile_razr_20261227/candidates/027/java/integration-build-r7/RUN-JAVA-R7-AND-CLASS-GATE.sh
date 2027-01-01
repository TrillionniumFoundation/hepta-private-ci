#!/usr/bin/env bash
set -euo pipefail
# Fresh isolated source archive is verified and extracted by the pinned HOST bootstrap.
# Only Java compilation and original class gates; no device, signing or installation.
razr_release_root=${1:?absolute remote release directory required}
case "$razr_release_root" in /*) ;; *) exit 64 ;; esac
razr_java_source="$razr_release_root/continuation028-build-source-r7/source"
razr_apk_source="$razr_release_root/continuation028-build-source-r7/packager"
razr_driver_logs="$razr_release_root/continuation028-java-r7-driver-logs"
mkdir -m 700 "$razr_driver_logs"

python3 -I -B "$razr_java_source/build_java_overlay.py" \
  --java-root "$razr_java_source/java" \
  --jar-026 /home/qq/hepta-razr-daf91a-20261231/release022/package026-candidate-r1/compiled-app.jar \
  --android-jar /home/qq/hepta-razr-final-e20-20261229/app-candidate013/deps/compiler/android.jar \
  --android-jar-sha256 d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a \
  --java /home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/jdk/bin/java \
  --out "$razr_release_root/continuation028-java-build-r7" \
  >"$razr_driver_logs/java.stdout" 2>"$razr_driver_logs/java.stderr"

python3 -I -B "$razr_apk_source/check_original_class_abi.py" \
  --packager "$razr_apk_source/package027.py" \
  --parent026-result /home/qq/hepta-razr-daf91a-20261231/release022/package026-candidate-r1/build-r1/BUILD-RESULT.json \
  --toolchain /home/qq/hepta-razr-final-e20-20261229/app-candidate018/inputs-r3.json \
  --legacy-builder018 /home/qq/hepta-razr-final-e20-20261229/app-candidate018/build_candidate018-r2.py \
  --overlay-result "$razr_release_root/continuation028-java-build-r7/RESULT.json" \
  --out "$razr_release_root/continuation028-class-gate-r7" \
  >"$razr_driver_logs/class-gate.stdout" 2>"$razr_driver_logs/class-gate.stderr"
