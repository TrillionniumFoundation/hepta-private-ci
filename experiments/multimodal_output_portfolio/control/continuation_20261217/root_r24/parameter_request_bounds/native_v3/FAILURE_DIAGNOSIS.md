{
  "schema": "hepta.R24.parameter-bounds.v2-memory-failure-diagnosis.v1",
  "status": "ACTUAL_BUILD_FAILURE_NOT_A_PRODUCT_TEST",
  "job": "1a29d98c7e8-d253-9faf",
  "actual": {
    "RESULT": {
      "bytes": 73719,
      "sha256": "b344f3aa3a3fa2a09a886c3a2bcee2b97e773c52a5f75fe55df08fd16e138ec8",
      "git_blob": "54336f1f49e812454700c936a276599ed697778b"
    },
    "MANIFEST": {
      "bytes": 31364,
      "sha256": "716418580b7907665a80b02ffa57ec2e4c686e140e68bee87fc4a72c153f7554",
      "git_blob": "de520816d977a5eec5bd16a299aa1c2a2defff37"
    },
    "STATUS": {
      "bytes": 556,
      "sha256": "349ad34030976299debda572535401c91df9dceaee10bd6fb6aec680a1061c4d",
      "git_blob": "caff1863d2b4c7a4757e6a3de5e4a986a04ad9e9"
    },
    "OUTPUT": {
      "bytes": 1795,
      "sha256": "a592df4c2bbeaeeca4739a53c26f32f18fd324843be8afbd2ff69df962b3b440",
      "git_blob": "9dca9cc5166126f619d52b4a7aaa495a0e7335f5"
    },
    "STDOUT": {
      "bytes": 10696,
      "sha256": "778b7f5c68f2bb651634b22dee22dbd713b633671242acbd98e964ea6ce27866",
      "git_blob": "9240df92753c2c1eaf37762def475299839e17bb"
    },
    "STDERR": {
      "bytes": 8014,
      "sha256": "f7bb334df6b6acede9ec50d944d7ab7f24add8da10d6da5f07b1cb672662aa44",
      "git_blob": "fd0c07b48dbb5c9b13a9f881a9f84a80cccae0fa"
    },
    "TRACE": {
      "bytes": 20926,
      "sha256": "3d5ef809ea55b78e52cd67a71c2effa3d8550bb47a331be5164570ec24037236",
      "git_blob": "fd22189b8fb278f1cc94d39f14f9de007abf786f"
    },
    "DEPENDENCIES": {
      "bytes": 44588,
      "sha256": "02201042a4d6fd4d1fe21e9845c58ab0d6f9c842c86ce0d8fe83745f36745c02",
      "git_blob": "ead143533316543d92560fc71147d6d7b2e62318"
    }
  },
  "replay": {
    "checks": 15,
    "check_names": [
      "full actual PARAM_V2_FAIL_STDOUT",
      "full actual PARAM_V2_FAIL_STDERR",
      "full actual PARAM_V2_FAIL_TRACE",
      "full actual PARAM_V2_FAIL_DEPENDENCIES",
      "actual terminal failed1 no timeout",
      "terminal full result/manifest",
      "metadata0 and build101 at command18",
      "all semantic and fmt claims false",
      "zero product test/fmt commands",
      "complete 15 actual forwards",
      "actual generic-array host fixed linker",
      "actual host custom-build artifact",
      "actual host script executed",
      "actual types metadata allocation diagnostic",
      "actual build-finished false"
    ],
    "forwards": 15,
    "artifact_count": 10,
    "command_count": 18,
    "wall_seconds": 2.528101653093472,
    "diagnostic": "error: failed to create encoded metadata from file: Cannot allocate memory (os error 12)\n\n",
    "host": {
      "arguments": [
        "--crate-name",
        "build_script_build",
        "--edition=2015",
        "/home/qian-qi/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/generic-array-0.14.7/build.rs",
        "--error-format=json",
        "--json=diagnostic-rendered-ansi,artifacts,future-incompat",
        "--crate-type",
        "bin",
        "--emit=dep-info,link",
        "-C",
        "embed-bitcode=no",
        "--cfg",
        "feature=\"more_lengths\"",
        "--check-cfg",
        "cfg(docsrs,test)",
        "--check-cfg",
        "cfg(feature, values(\"more_lengths\", \"serde\", \"zeroize\"))",
        "-C",
        "metadata=55a6b1b6deb38b31",
        "-C",
        "extra-filename=-c5f9ca42a2021e51",
        "--out-dir",
        "/home/qian-qi/HeptaRuntimeTasks/ndu-r24-parameter-request-bounds-native-v2/cargo-target/debug/build/generic-array-c5f9ca42a2021e51",
        "-C",
        "strip=debuginfo",
        "-L",
        "dependency=/home/qian-qi/HeptaRuntimeTasks/ndu-r24-parameter-request-bounds-native-v2/cargo-target/debug/deps",
        "--extern",
        "version_check=/home/qian-qi/HeptaRuntimeTasks/ndu-r24-parameter-request-bounds-native-v2/cargo-target/debug/deps/libversion_check-16088b8abec924db.rlib",
        "--cap-lints",
        "allow",
        "-C",
        "linker=/usr/bin/cc",
        "-C",
        "link-arg=-Wl,--threads=1"
      ],
      "compiler": "/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustc",
      "cwd": "/home/qian-qi/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/generic-array-0.14.7",
      "host": true,
      "schema": "hepta.parameter-bounds.cargo-rustc-forward.v1"
    },
    "old_source_as_limit": 536870912,
    "no_peak_rss_or_vma_observed": true
  },
  "established": [
    "The complete actual forwarding trace has 15 records. The generic-array host custom build received the pinned cc and one-thread linker flags, emitted its compiler artifact, and executed its build script. The previous host flag propagation blocker was crossed.",
    "Ten real compiler-artifact messages precede the codex-hepta-types metadata allocation error; Cargo reports build-finished false and returns 101. The parent is a definite failed1, not a timeout.",
    "All selected product test methods and required just fmt remain unexecuted. The dependency failure is not an expected old semantic failure.",
    "The admitted real archive/source preflight succeeded. The post-build external registry source comparison is after the rc0 gate and was not reached; this receipt does not claim it ran.",
    "The v2 source set child RLIMIT_AS to at most 536870912 bytes, clamped to stricter inherited limits. It did not record actual pre-exec AS or peak RSS/VMA. We therefore cannot identify a unique resource cause from the old receipts."
  ],
  "official_sources": [
    {
      "url": "https://github.com/rust-lang/rust/blob/1.96.0/compiler/rustc_metadata/src/rmeta/encoder.rs",
      "upstream_git_blob": "8bf919dab8e79d96cd2c8e9f48e42aab731979ce",
      "evidence": "EncodedMetadata::from_path opens a nonempty metadata file and calls unsafe Mmap::map(file). Exact observed release source, not a disassembly of the installed compiler."
    },
    {
      "url": "https://github.com/rust-lang/rust/blob/1.96.0/compiler/rustc_data_structures/src/memmap.rs",
      "upstream_git_blob": "d64a5862f4e76bfbef597c3af08cce97ffbb2939",
      "evidence": "On the normal non-wasm/non-Miri path, Mmap::map uses memmap2 MmapOptions::map_copy_read_only; it does not implement an eager whole-file allocation."
    },
    {
      "url": "https://man7.org/linux/man-pages/man2/getrlimit.2.html",
      "evidence": "RLIMIT_AS bounds virtual address space and can make mmap, brk or mremap return ENOMEM."
    },
    {
      "url": "https://man7.org/linux/man-pages/man2/getrusage.2.html",
      "evidence": "Linux ru_maxrss is in KiB. RUSAGE_CHILDREN reports the largest child, not summed or maximum concurrent process-tree RSS."
    },
    {
      "url": "https://docs.kernel.org/admin-guide/cgroup-v2.html",
      "evidence": "memory.max limits cgroup-accounted memory including anonymous memory, file cache and kernel memory. It is not the virtual address-space limit or a pure RSS limit; certain allocation failures can return ENOMEM without an OOM kill."
    }
  ],
  "decision": {
    "scope": "New separately frozen fresh-root v3 request, never a retry under the old key",
    "child_RLIMIT_AS_requested_bytes": 1073741824,
    "clamp_stricter_inherited_soft_and_hard": true,
    "H_memory_max_bytes": 536870912,
    "other_CPU_wall_filesize_FD_core_resource_limits": "unchanged",
    "observations": "Add actual compiler pre-exec AS pairs to the full forwarding trace. Add cumulative largest-reaped-child and parent maxRSS snapshots in KiB after capture and at publication, with explicit non-summed/non-per-command/non-cgroup-peak scope.",
    "scientific_and_product_sources": "unchanged",
    "real_dependencies_and_tests": "unchanged; no substitute types or dependency implementation",
    "permission_scope": "Existing task authorization; no host namespace/controller/permission edits, no dependency installation",
    "uncertainty": "The mmap/AS interpretation is a supported next diagnostic intervention, not proof of the sole cause or assurance v3 will succeed."
  },
  "v3_native_runs": 0
}
