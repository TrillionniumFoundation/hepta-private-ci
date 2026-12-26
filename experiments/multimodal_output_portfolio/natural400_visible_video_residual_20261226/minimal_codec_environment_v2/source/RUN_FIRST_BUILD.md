# Independent offline codec environment

This profile builds a new owned codec-only venv. It does not repair or complete the failed39-package encoder environment. All source and actual build identities are independent.

## Frozen local inputs

CPython3.12.3: /usr/bin/python3.12,8014048 bytes,SHA256665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a.

The observed OS-distribution pip24.0 wheel is /usr/share/python-wheels/pip-24.0-py3-none-any.whl,1756974 bytes,SHA256e995a37590643450898cfa5bd5113831a547506cd545c335a409339d0c1e87ab. This differs from the undownloaded PyPI pip wheel; no equivalence is claimed. Its actual vendoring switch is DEBUNDLED=False.

The two completed retained wheels are av19.1.0 (29627860 bytes,11b038fd6a842030fb7d2bc9bb43c1fe3fe57009f98fe7c9ac9a5c26e1c4c190) and NumPy2.4.6 (16645538 bytes,90f9849678c75fe7afa2d348ac842c168b0a4d3d61919687216dfc547976d853). CODEC_INSTALL_PLAN.json contains their exact existing absolute paths. Actual ZIP CRC and metadata were read without importing or installing them. Neither declares Requires-Dist. The PyAV wheel actually contains av/_bundle.abi3.so.

## Authorized execution order after publication

1. Check every frozen source, actual root Git publication, base interpreter, venv module, and all three complete local wheel bytes.
2. Preserve local wheel copies and full METADATA/WHEEL returns. Create a new venv using --without-pip --copies.
3. Invoke that owned venv with the pinned local pip wheel's normal __main__. Use --isolated --no-index --no-deps --no-compile --only-binary=:all: --require-hashes. PIP_CONFIG_FILE=/dev/null is explicitly propagated to the installer. The actual pinned pip configuration.py reads that variable even with --isolated and returns before loading global/site/user configuration. An audit hook rejects network connection attempts. No package downloads or package resolver changes are authorized.
4. Run the metadata probe in the same venv. Require exactly av19.1.0,NumPy2.4.6,pip24.0; retain the actual Python, module origins, every installed file, loaded native libraries, PyAV linked-library versions and av.open documentation. There are0media opens,0decode/model/encoder calls.
5. Preserve all three subprocess requests/terminal states/stdout/stderr, originals and any failure prefix. Seal the complete environment ZIP, including the explicitly recorded standard lib64->lib symlink, and verify every member SHA/CRC/EOF.
6. A complete internal result is insufficient by itself: the normal operator job must independently be exit0,complete,durable and untruncated. Root supplies that actual binding to a later separately authorized Range profile.

## Exact CLI template

/usr/bin/python3.12 -I -S -B /home/qian-qi/HeptaRuntimeTasks/ndu-minimal-codec-environment-29c21622-20261226-v2/frozen_source/build_codec_environment.py --source /home/qian-qi/HeptaRuntimeTasks/ndu-minimal-codec-environment-29c21622-20261226-v2/frozen_source --source-manifest-sha256 SOURCE_MF --publication /home/qian-qi/HeptaRuntimeTasks/ndu-minimal-codec-environment-29c21622-20261226-v2/ROOT_ACTUAL_PUBLICATION.json --publication-sha256 ACTUAL_PUB_SHA --published-commit ACTUAL_COMMIT --output /home/qian-qi/HeptaRuntimeTasks/ndu-minimal-codec-environment-29c21622-20261226-v2/first_build_v2

Normal budget420s,one CPU,2GiB,nice15. Subprocess limits60/180/60s for venv/pip/probe. Complete output tree cap512MiB,ZIP256MiB,14000files,at least1GiB free at entry. No retries,overwrite,production installation,global package mutation,network,annotations,media or model execution.

The exact normal request is outside frozen_source in NORMAL_START_template.json. Replace only the actual publication SHA and commit after root verification. Any prior output at first_build_v2 causes create-only refusal.
