# HIA actual032 singleton OWNER source candidate r5

This is a host-only, source-level continuation of r4. It is not an APK, a phone
test result, or a completed RSI foundation model. The current UI supplies one
complete original OWNER. HIA evaluates the previously admitted scalar Core with
argument zero, selecting only index zero of that singleton. It does not infer
arbitrary instructions or create an additional approval, request, budget, model,
permission grant, or resource owner.

## Integration boundary

The two original r4 admission sources and scalar interpreter remain byte-for-byte
their Git blobs from r4. HiaCompiledScalar is the original admitted 495-byte
canonical Core's generated scalar representation. HiaManualOwnerAdmission is the
new bridge. It parses the original complete OWNER and current selected UI budget,
uses the actual original selection, evaluates HIA before construction of the
owner-specific attempt and permission preparation, then uses those same
original objects at the original GeneralAppSession.start boundary. The new bridge
requires both the parsed current request budget and prepared intent budget to
equal the original UI budget in id, SHA256,
TTL and round count at both preparation and handoff. The broader r4 policy only
bounds a request by the UI ceiling; this singleton integration adds equality and
rejects a smaller or changed budget rather than changing the original start.

MainActivity has earlier binary edits that are absent from its reference Java
source. ApplyHiaManualOwner therefore accepts only the exact actual032 class
SHA256, adds one fresh local, prepares HIA only in manual mode after the original
budget preference read, and replaces only the original manual start call with a
static bridge carrying that local. Its transformer preserves the original
automatic start, asset admission, attempt identity, permission preparation, UI
ceiling, and all non-target methods. No broad MainActivity recompilation occurs.

A separate Python class-file reader verifies that every other original method's
method_info bytes are identical. For the target method it removes exactly the
allowed inserted nodes, reverses exactly the one manual call replacement, and
compares the entire original normalized instruction sequence, branch destinations,
exception ranges, original debug attributes, other code attributes, class header,
fields, and constant-pool prefix. Stack maps and maximum stack are recomputed.
Any unexpected difference stops the host build.

## Required real inputs

| Input | Bytes | SHA256 |
| --- | ---: | --- |
| actual032 product classes JAR | 8,368,658 | 185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378 |
| original Android SDK JAR | 27,768,026 | d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a |

The original MainActivity class inside the first JAR must have SHA256
685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16.

Use the real existing files. No generated stubs, modified dependency mirrors,
downloads, substituted baseline, or altered product source are accepted. Exact
paths confirmed by the parent are recorded in INPUT-PINS.json.

## Running a new host qualification

Materialize this entire standalone tree into a new source directory. Include
SOURCE-MANIFEST.json and verify its externally supplied SHA256 from the reviewed
delivery; do not generate a new manifest on the host to bypass source validation.
Use an existing JDK 21 Java executable. Supply an absolute new output directory
with an existing parent, disjoint from the source tree:

    python3 build_hia_manual_owner_r5.py \
      --baseline-jar /home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/hepta-032-classes.jar \
      --android-jar /home/qq/hepta-razr-final-e20-20261229/app-candidate013/deps/compiler/android.jar \
      --java /ABSOLUTE/EXISTING/JDK21/bin/java \
      --manifest-sha256 REVIEWED_SOURCE_MANIFEST_SHA256 \
      --out /ABSOLUTE/NEW/HIA_HOST_EXECUTION_DIRECTORY

The builder reads the original files, snapshots their verified bytes and all
source files inside the new output directory, and compiles exactly five product
sources against the real classes and SDK. It requires precisely eleven Java 8 class
outputs, transforms the pinned MainActivity, runs the independent method audit,
builds a host JAR preserving every other original JAR entry's bytes, and checks
ASM type/dataflow validity of MainActivity and the eleven added classes.

All process argv, timestamps, stdout, stderr, timeout state, exit codes, and hashes
are retained under commands/. RESULT.json distinguishes adapter compilation,
audited class insertion, and whole host qualification. Failed attempts remain
failed and must be preserved. Run a revised candidate under a new execution
identity and output directory. The builder contains no D8, APK creation, signing,
installation, device-shell, or phone operations.

## Evidence and remaining scope

The r4 original Core admission and 12-program / 26-Java-differential work belong
to their existing r4 evidence; this source candidate does not rerun them. Earlier
r5 local host-tool compilation logs were lost when the executor was rebuilt.
Recovered source bytes and any new execution must not inherit that missing
execution's validation claim. RECOVERY-NOTE.json records this distinction.

A successful RESULT.json from this builder closes only real actual032 adapter
compilation and independently audited host class insertion. It does not establish
Android/D8 compatibility, actual APK runtime calls, model inference, NPU/GPU use,
arbitrary HIA instructions, long-horizon RSI behavior, shopping/flight/memo app
completion, virtual-display isolation, or purchase authority. Those require
separate retained evidence from the authorized device owner. No previous model
retirement or user data deletion is performed by this source package.
