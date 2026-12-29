# Phone qualification V1 replay and artifact map

The source actually executed is in `executed/`: `GrowthAdreno.java`, `growth.comp`, `phone_host.py`, `INPUT.json`, and `MANIFEST.json`. The original upload bundle is `PHONE_INPUT_BUNDLE_V1.zip`. The exact downloaded 13-file host/device archive is `PHONE_EXECUTED_PUBLIC_V1.zip` (228114 bytes, SHA-256 `58392bc4673fb679a3ffa15334e7ae8e06c79bdf9a950e3c59fd82306687566e`). `EXECUTED_FILES.json` binds each extracted file.

The original durable host job is `1a2c2835106-49c7-17c28` on configured host `ai395`; its start, final status, and complete stdout/stderr are retained. It ran `/usr/bin/python3` to extract the exactly bound bundle into `/home/qq/hcsn-growth-85cbbb-20261229-v1` and execute its `phone_host.py`. The script records every compiler, ADB push/hash, phone execution and pull command in `executed/executed_v1/HOST_RESULT.json`. The precise device argv is in `EXECUTION_INTENT.json`.

## Local independent review

In the original authorized environment:

```bash
python /home/agent/hcsn_85cbbb4d4f72_continuation/growth_runtime/phone/verify_phone.py
```

This does not contact the phone. It binds the device output and source manifests, compares actual saved 26/27/28 weights byte for byte with the input, reruns the frozen CPU implementation, checks every raw GPU output, exact cross-generation protection, all metadata boundaries, and actual GPU weight/output digests. The original source/model paths are explicit at the top of the script. `INDEPENDENT_REVIEW.json` records this executed review, and `saved_model_bindings/` contains the exact four `.npy` files checked.

## Fresh phone execution

The original attempt is intentionally single-use. `phone_host.py` refuses an existing host output directory or device task directory. Reissuing the same H process idempotency key reconciles the original job and does not run the phone again.

For a new experiment, extract the original input bundle into a new host task directory. Choose a new task-specific `/data/local/tmp/hepta-hcsn-growth-...` directory and record that explicit configuration as a new version: changing the `REMOTE` constant in the runner also requires regenerating its entry in `MANIFEST.json`. Keep the qualified Java, shader, weight arrays, error budget, and numeric deadline bound to their original SHA-256 values. Verify the device serial and `XT2551-3` model. Run the runner only after these bindings are reviewable. Do not overwrite or reinterpret V1 receipts.

The runner reads the previously verified tool paths and SHA-256 values from the old build report. They are copied into the actual host receipt: JDK 17 Java/javac, the real Android platform jar, and D8 jar. Any missing or changed tool causes rejection. It uses javac and D8, not APK installation, then invokes the standalone class with a 45-second external device watchdog and a 30-second internal numeric deadline. A blocked GPU driver is bounded by the external process watchdog. All phone writes are confined to the task directory.

The local CPU review requires NumPy and the frozen stem/growth source. No training library, optimizer, external model, private owner directory, or key is a dependency. The GLES arithmetic is a separately named profile and never inherits HIA or prior-phone qualification.
