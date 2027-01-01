# Actual parser/import successor audit

The exact r5 unsigned APK passed one HOST byte audit, followed by an independent local review of all 100 archived original records. The APK contains 23 reviewed Java sources plus two build tools. Original 026 to this product: 41 strict ABI rows, 158 accessor rows, 41,491 DEX method IDs across two partitions, and no exemptions. Relative to the previously audited r4 JAR, only PublicOwnGroupPhysicalFence.class and LocalModelImport.class changed; 2,826 classes remained identical, with no additions or removals.

The final audit entry is `generated-r2/audit_unsigned_apk_successor_r1.py`. It accepts a closed `--request` JSON and its explicit `--request-sha256`. The request contains exact result, Java result, Java JAR, previously audited JAR file references and a fresh output directory. The Java manifest, recipe, packager, native API31/JNI, stem/head and eight runtime identities are fixed by the entry. The request and private original archive are intentionally not published. The original archive can be supplied by an authorized project operator for `actual-r5-a1/verify_archive.py`. Large JSON ABI records remain in that archive rather than separate disk copies.

The eight new HOST qualification checks concern metadata coverage, refusal of missing/duplicate rows, stale counts and class-family isolation. Their old r4 producer-shape input is explicitly historical. They did not constitute the actual r5 audit and did not rerun an Android build or an original gate tool.

The source-only signing-preparer review is a review of the preparation contract. It neither signs nor installs the APK. Current personal Notes history SampleContext retains its existing display-greater-than-one restriction, documented separately as a compatibility blocker.

This audit establishes build and packaged-byte identity. It does not establish App UID HTP execution, task success, HMX tensor utilization, general foundation-model ability, or retirement/removal of the three retained native payloads. Snapdragon HTP custom-scalar FP32 execution and HMX tensor utilization must be reported separately.
