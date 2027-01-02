# HOST Java boundary tests

This directory is excluded from every Android build. It compiles the real pinned
production Dense, Receipts, Native and Scoped classes with the unchanged original
DenseKernel interface and nine exact AOSP org.json source files. It does not compile
the full App or use an Android SDK.

The three android.os classes are explicit HOST test ports. UID/TID and time domains
are test identities; suspend, Android permissions and real phone clocks are untested.
The native DSO is named libhepta_host_failures_only.so. It performs no QNN operation.
It throws during allocation and returns only labelled cleanup-pending fixtures.
Reflection injects synthetic retained handles so the actual Java wrapper can be
checked for pending retry, journal failure retention and UI cancellation forwarding.
No successful HTP output or successful native cleanup is manufactured.

Run with JDK 17+ and a real Linux C compiler:

```sh
python3 run_host_java_tests.py \
  --source-root ../source \
  --json-root /absolute/google/jre_emul/android/platform/libcore/json/src/main/java/org/json \
  --json-identities AOSP-JSON-SOURCE-IDENTITIES.json \
  --dense-kernel /absolute/repository/tools/hcsn/mobile_razr_20261227/candidates/021/leased_stem_phone_gles/source/org/trillionnium/hepta/hcsn/renewal/LeasedStemDenseKernel.java \
  --out /absolute/new-owned-host-output
```

The runner verifies exact source hashes, source sizes and all nine original AOSP
Git blob identities before compiling. Inputs are snapshotted into a new output
directory. Production/test compilation uses -Xlint:all -Werror; the original AOSP
sources are compiled separately and retained without modification. Every compiler
and test exit code, stdout/stderr digest and input identity is recorded, including
timeout logs. Java execution uses -Xcheck:jni. The cancellation test holds its
failure-only retirement callback blocked until the actual owner Thread is observed
waiting inside LeasedStemHtpDense.close and Thread.join; a scheduling delay alone
cannot satisfy the ordering assertion.

A successful result proves only the 46 listed HOST failure/parser tests. It does
not prove App integration, Android execution, native QNN behavior, HTP precision,
the 64-candidate deadline, surviving original-owner reconciliation, or a business
task. The App cleanup-caller ownership path remains a separate required gate.

If the runtime image has a real compiler module but omits JNI headers, supply
--jni-include pointing to the exact original OpenJDK21u jni.h and linux/jni_md.h.
Their two frozen Git objects, byte counts and SHA256 values are checked and the
headers are snapshotted. This option does not claim to provide an Android NDK.
