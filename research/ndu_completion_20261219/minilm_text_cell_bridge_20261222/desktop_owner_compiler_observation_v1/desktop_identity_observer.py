"""Bounded desktop identity observation; no compiler, child, network, or file write.
Run once with /usr/bin/python3.12 -I -S -B. All data inputs are exact embedded
templates; only standard-library code is imported. The outer H owns transport.
This is observation, never a resource reservation or an accepted host epoch.
"""
import os
import sys
import time
import stat
import json
import hashlib
import signal
import resource
import re

START = time.monotonic()
PHASE = "work"
DEADLINE = START + 420.0
LIMITS = {
    "work_seconds": 420, "final_seconds": 470, "outer_H_seconds": 500,
    "address_space_bytes": 512 << 20, "returned_bytes": 2 << 30,
    "requested_bytes": 3 << 30, "file_bytes": 512 << 20,
    "read_calls": 32768, "open_attempts": 1024, "metadata_calls": 32768,
    "readlink_calls": 4096, "statvfs_calls": 2, "unique_objects": 128, "aliases": 128,
    "file_block_bytes": 1 << 20, "small_block_bytes": 64 << 10,
    "maps_bytes_per_sample": 1 << 20, "mountinfo_bytes_per_sample": 256 << 10,
    "small_file_bytes": 64 << 10, "cgroup_ancestors": 16,
    "path_components_per_resolution": 256, "symlinks_per_resolution": 40,
    "stdout_bytes": 4 << 20, "errors": 32,
}
COUNTS = {k: 0 for k in (
    "requested_bytes", "returned_bytes", "read_calls", "open_attempts",
    "opened_descriptors", "close_attempts", "closed_descriptors",
    "metadata_calls", "readlink_calls", "statvfs_calls",
    "full_hashes_completed", "full_hash_bytes", "directory_enumerations",
)}
RESULT = {
    "schema": "hepta.minilm.desktop-identity-observation.v1",
    "host_alias": "desktop", "limits": LIMITS, "prefix": [],
    "first_error": None, "errors": [], "close_errors": [],
    "observation_complete": False, "ready": False,
    "resource_reservation": False, "atomic_snapshot": False,
    "compiler_invocations": 0, "child_processes": 0,
    "application_file_writes": 0, "application_network_requests": 0,
    "third_party_imports": 0, "explicit_foreign_function_calls": 0,
    "model_invocations": 0, "numeric_epoch_accepted": False,
    "original_sources_modified": False, "negative_path_observations_are_time_local": True,
    "input_templates": {}, "aliases_before": {}, "aliases_after": {},
    "objects_before": {}, "objects_after": {}, "owner_roles": {},
    "owner_role_evidence": {}, "missing_owner_roles": [],
    "work_complete": False, "final_checks_complete": False,
    "actual_counts_scope": (
        "Instrumented application reads and filesystem metadata only; "
        "CPython startup and standard-library import internals are not counted. "
        "H must independently bound the process and retain complete stdout."
    ),
}
OPEN_FDS = set()
ROLE_NAMES = (
    "python", "ctypes_init_py", "ctypes_init_pyc", "ctypes_endian_pyc",
    "ctypes_endian_py", "ctypes_extension", "hashlib_extension", "loader",
    "libc", "libcrypto", "libexpat", "libffi", "libm", "libz", "libzstd",
)
SONAMES = {
    "loader": "ld-linux-x86-64.so.2", "libc": "libc.so.6",
    "libcrypto": "libcrypto.so.3", "libexpat": "libexpat.so.1",
    "libffi": "libffi.so.8", "libm": "libm.so.6",
    "libz": "libz.so.1", "libzstd": "libzstd.so.1",
}
LIBDIR = "/usr/lib/x86_64-linux-gnu"
PLAN = None
ORIGINAL = None
MODULES = {}
TEMPLATES = {
    "original_tool_plan": (b"{\"schema\":\"ndu.owner.compiler-profile-plan.v1\",\"toolchain\":\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu\",\"version\":\"1.96.0\",\"target\":\"x86_64-unknown-linux-gnu\",\"files\":[\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/cargo\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustc\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustdoc\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/libLLVM-22-rust-1.96.0-stable.so\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/libLLVM.so.22.1-rust-1.96.0-stable\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/librustc_driver-4d71126a08f22b4a.so\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld/ld.lld\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld/ld64.lld\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld/lld-link\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld/wasm-ld\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/rust-lld\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/rust-objcopy\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/wasm-component-ld\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libaddr2line-7332afdb7c497c18.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libaddr2line-7332afdb7c497c18.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libadler2-1a5ed75d5c26ebee.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libadler2-1a5ed75d5c26ebee.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/liballoc-014953c3b9baf9fb.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/liballoc-014953c3b9baf9fb.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libcfg_if-3ff0fef50080def9.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libcfg_if-3ff0fef50080def9.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libcompiler_builtins-5038ab22032f73aa.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libcompiler_builtins-5038ab22032f73aa.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libcore-453f32fa017ed245.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libcore-453f32fa017ed245.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libgetopts-0b3980d38c46cbac.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libgetopts-0b3980d38c46cbac.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libgimli-450bda1d0c598761.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libgimli-450bda1d0c598761.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libhashbrown-59596c199a54ca21.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libhashbrown-59596c199a54ca21.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/liblibc-1dc420fbe18863eb.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/liblibc-1dc420fbe18863eb.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libmemchr-abefe77331704504.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libmemchr-abefe77331704504.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libminiz_oxide-da87283dcee16634.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libminiz_oxide-da87283dcee16634.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libobject-ab914635bf0ede63.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libobject-ab914635bf0ede63.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libpanic_abort-5d13bb2d644afba1.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libpanic_abort-5d13bb2d644afba1.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libpanic_unwind-de60adb9058f5162.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libpanic_unwind-de60adb9058f5162.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libproc_macro-b6ff7ed453125e73.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libproc_macro-b6ff7ed453125e73.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libprofiler_builtins-c2b8a712f5c70538.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libprofiler_builtins-c2b8a712f5c70538.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.asan.a\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.dfsan.a\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.lsan.a\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.msan.a\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.rtsan.a\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.safestack.a\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.tsan.a\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_demangle-c5d0e250bd248df9.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_demangle-c5d0e250bd248df9.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_literal_escaper-90ab8976e94d9711.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_literal_escaper-90ab8976e94d9711.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_std_workspace_alloc-b42ee6d8f028df8b.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_std_workspace_alloc-b42ee6d8f028df8b.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_std_workspace_core-bb7de4782468bc6a.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_std_workspace_core-bb7de4782468bc6a.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_std_workspace_std-4731704abae0d805.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_std_workspace_std-4731704abae0d805.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libstd-46ee58edabb6fcaa.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libstd-46ee58edabb6fcaa.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libstd-46ee58edabb6fcaa.so\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libstd_detect-f73b3ef316290e55.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libstd_detect-f73b3ef316290e55.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libsysroot-71eee0ccbf025341.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libsysroot-71eee0ccbf025341.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libtest-c830b9f4a6939ed2.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libtest-c830b9f4a6939ed2.rmeta\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libunwind-1f32b2b1ac1120c6.rlib\",\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libunwind-1f32b2b1ac1120c6.rmeta\",\"/usr/bin/x86_64-linux-gnu-ar\",\"/usr/bin/x86_64-linux-gnu-as\",\"/usr/bin/x86_64-linux-gnu-gcc-13\",\"/usr/bin/x86_64-linux-gnu-ld.bfd\",\"/usr/lib/gcc/x86_64-linux-gnu/13/crtbegin.o\",\"/usr/lib/gcc/x86_64-linux-gnu/13/crtbeginS.o\",\"/usr/lib/gcc/x86_64-linux-gnu/13/crtend.o\",\"/usr/lib/gcc/x86_64-linux-gnu/13/crtendS.o\",\"/usr/lib/gcc/x86_64-linux-gnu/13/libgcc.a\",\"/usr/lib/gcc/x86_64-linux-gnu/13/libgcc_eh.a\",\"/usr/lib/gcc/x86_64-linux-gnu/13/libgcc_s.so\",\"/usr/lib/x86_64-linux-gnu/Scrt1.o\",\"/usr/lib/x86_64-linux-gnu/crti.o\",\"/usr/lib/x86_64-linux-gnu/crtn.o\",\"/usr/lib/x86_64-linux-gnu/libc.so\",\"/usr/lib/x86_64-linux-gnu/libc.so.6\",\"/usr/lib/x86_64-linux-gnu/libc_nonshared.a\",\"/usr/lib/x86_64-linux-gnu/libgcc_s.so.1\",\"/usr/lib/x86_64-linux-gnu/libm.so.6\",\"/usr/lib/x86_64-linux-gnu/libstdc++.so.6\",\"/usr/libexec/gcc/x86_64-linux-gnu/13/cc1\",\"/usr/libexec/gcc/x86_64-linux-gnu/13/collect2\"],\"manifests\":[{\"path\":\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/components\",\"pin\":{\"bytes\":308,\"sha256\":\"d1bc19799d12def60801d02b4bb85637b2664767d341a83024718ac24933f323\"}},{\"path\":\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/manifest-cargo-x86_64-unknown-linux-gnu\",\"pin\":{\"bytes\":1532,\"sha256\":\"5b2160ec3635b8c8f3129f12cbeee078d55d882f9362313e56e9fd484febe8ba\"}},{\"path\":\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/manifest-rustc-x86_64-unknown-linux-gnu\",\"pin\":{\"bytes\":1691,\"sha256\":\"a5a5a22bac0a93e4a63a6330e631d50eeb4acb1b26a4be52834dc5492364ad5d\"}},{\"path\":\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/manifest-rust-std-x86_64-unknown-linux-gnu\",\"pin\":{\"bytes\":5063,\"sha256\":\"5a4fc2b7850e950cb09ba0f8ff33cccfdaafd325143937f6cc9624e8f80ec6cd\"}},{\"path\":\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/multirust-config.toml\",\"pin\":{\"bytes\":891,\"sha256\":\"23389be805e8c3d23d8a3733ebaf6889d0dc02a17c26aa517b97633c1522e9e8\"}}],\"fixed\":[{\"path\":\"/usr/bin/python3.14\",\"pin\":{\"bytes\":7477160,\"sha256\":\"52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41\"}},{\"path\":\"/usr/bin/git\",\"pin\":{\"bytes\":4551864,\"sha256\":\"d568b97d259381d6dc350a67339e62f1043b8136a08783e1a956e0b80907aac7\"}},{\"path\":\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustc\",\"pin\":{\"bytes\":646032,\"sha256\":\"ba4b837efb6612dfa8d941c5a72b8a50d1d03a0f36216743b173949aa8d9eb75\"}},{\"path\":\"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/cargo\",\"pin\":{\"bytes\":42865872,\"sha256\":\"f30f9fd1b1d0b8fd10dc33219eb4cd4bec3543f40e434ac71f5a03fd0359063f\"}},{\"path\":\"/usr/bin/x86_64-linux-gnu-gcc-13\",\"pin\":{\"bytes\":1023032,\"sha256\":\"ce54036f9c38831301bef29ecc26f99030204edaf82f244b58a5678f5e47c158\"}},{\"path\":\"/usr/bin/x86_64-linux-gnu-ld.bfd\",\"pin\":{\"bytes\":1890472,\"sha256\":\"0dcc0b9181fe2263dc83173d516728c3894eab796e32c498539dcb778ecfe6ad\"}},{\"path\":\"/usr/libexec/gcc/x86_64-linux-gnu/13/cc1\",\"pin\":{\"bytes\":30619688,\"sha256\":\"51e2ab3421d97196067841f65fdbe0976b2a2945e96ed44a19d5edb6582479de\"}}],\"scope\":\"Full listed installed Rust compiler/host std manifests plus named native toolchain inputs. Current OS/runtime beyond these listed files is not claimed hermetic; no package install or rustup invocation.\"}\n", {"bytes":13780,"sha256":"208aaae1a26fe569cfcc4760d8608958a13c2c426e58e59d22ada812c2cc6473","git_blob":"51ca68590cb2a6fc17979cbff36af1e1a630d946"}),
    "desktop_tool_plan": (b"{\n  \"schema\": \"ndu.owner.compiler-profile-plan.v1\",\n  \"toolchain\": \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu\",\n  \"version\": \"1.96.0\",\n  \"target\": \"x86_64-unknown-linux-gnu\",\n  \"files\": [\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/cargo\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustc\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustdoc\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/libLLVM-22-rust-1.96.0-stable.so\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/libLLVM.so.22.1-rust-1.96.0-stable\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/librustc_driver-4d71126a08f22b4a.so\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld/ld.lld\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld/ld64.lld\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld/lld-link\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld/wasm-ld\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/rust-lld\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/rust-objcopy\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/bin/wasm-component-ld\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libaddr2line-7332afdb7c497c18.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libaddr2line-7332afdb7c497c18.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libadler2-1a5ed75d5c26ebee.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libadler2-1a5ed75d5c26ebee.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/liballoc-014953c3b9baf9fb.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/liballoc-014953c3b9baf9fb.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libcfg_if-3ff0fef50080def9.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libcfg_if-3ff0fef50080def9.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libcompiler_builtins-5038ab22032f73aa.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libcompiler_builtins-5038ab22032f73aa.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libcore-453f32fa017ed245.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libcore-453f32fa017ed245.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libgetopts-0b3980d38c46cbac.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libgetopts-0b3980d38c46cbac.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libgimli-450bda1d0c598761.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libgimli-450bda1d0c598761.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libhashbrown-59596c199a54ca21.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libhashbrown-59596c199a54ca21.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/liblibc-1dc420fbe18863eb.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/liblibc-1dc420fbe18863eb.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libmemchr-abefe77331704504.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libmemchr-abefe77331704504.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libminiz_oxide-da87283dcee16634.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libminiz_oxide-da87283dcee16634.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libobject-ab914635bf0ede63.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libobject-ab914635bf0ede63.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libpanic_abort-5d13bb2d644afba1.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libpanic_abort-5d13bb2d644afba1.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libpanic_unwind-de60adb9058f5162.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libpanic_unwind-de60adb9058f5162.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libproc_macro-b6ff7ed453125e73.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libproc_macro-b6ff7ed453125e73.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libprofiler_builtins-c2b8a712f5c70538.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libprofiler_builtins-c2b8a712f5c70538.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.asan.a\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.dfsan.a\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.lsan.a\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.msan.a\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.rtsan.a\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.safestack.a\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc-stable_rt.tsan.a\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_demangle-c5d0e250bd248df9.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_demangle-c5d0e250bd248df9.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_literal_escaper-90ab8976e94d9711.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_literal_escaper-90ab8976e94d9711.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_std_workspace_alloc-b42ee6d8f028df8b.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_std_workspace_alloc-b42ee6d8f028df8b.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_std_workspace_core-bb7de4782468bc6a.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_std_workspace_core-bb7de4782468bc6a.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_std_workspace_std-4731704abae0d805.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/librustc_std_workspace_std-4731704abae0d805.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libstd-46ee58edabb6fcaa.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libstd-46ee58edabb6fcaa.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libstd-46ee58edabb6fcaa.so\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libstd_detect-f73b3ef316290e55.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libstd_detect-f73b3ef316290e55.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libsysroot-71eee0ccbf025341.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libsysroot-71eee0ccbf025341.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libtest-c830b9f4a6939ed2.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libtest-c830b9f4a6939ed2.rmeta\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libunwind-1f32b2b1ac1120c6.rlib\",\n    \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/x86_64-unknown-linux-gnu/lib/libunwind-1f32b2b1ac1120c6.rmeta\",\n    \"/usr/bin/x86_64-linux-gnu-ar\",\n    \"/usr/bin/x86_64-linux-gnu-as\",\n    \"/usr/bin/x86_64-linux-gnu-gcc-13\",\n    \"/usr/bin/x86_64-linux-gnu-ld.bfd\",\n    \"/usr/lib/gcc/x86_64-linux-gnu/13/crtbegin.o\",\n    \"/usr/lib/gcc/x86_64-linux-gnu/13/crtbeginS.o\",\n    \"/usr/lib/gcc/x86_64-linux-gnu/13/crtend.o\",\n    \"/usr/lib/gcc/x86_64-linux-gnu/13/crtendS.o\",\n    \"/usr/lib/gcc/x86_64-linux-gnu/13/libgcc.a\",\n    \"/usr/lib/gcc/x86_64-linux-gnu/13/libgcc_eh.a\",\n    \"/usr/lib/gcc/x86_64-linux-gnu/13/libgcc_s.so\",\n    \"/usr/lib/x86_64-linux-gnu/Scrt1.o\",\n    \"/usr/lib/x86_64-linux-gnu/crti.o\",\n    \"/usr/lib/x86_64-linux-gnu/crtn.o\",\n    \"/usr/lib/x86_64-linux-gnu/libc.so\",\n    \"/usr/lib/x86_64-linux-gnu/libc.so.6\",\n    \"/usr/lib/x86_64-linux-gnu/libc_nonshared.a\",\n    \"/usr/lib/x86_64-linux-gnu/libgcc_s.so.1\",\n    \"/usr/lib/x86_64-linux-gnu/libm.so.6\",\n    \"/usr/lib/x86_64-linux-gnu/libstdc++.so.6\",\n    \"/usr/libexec/gcc/x86_64-linux-gnu/13/cc1\",\n    \"/usr/libexec/gcc/x86_64-linux-gnu/13/collect2\"\n  ],\n  \"manifests\": [\n    {\n      \"path\": \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/components\",\n      \"pin\": null\n    },\n    {\n      \"path\": \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/manifest-cargo-x86_64-unknown-linux-gnu\",\n      \"pin\": null\n    },\n    {\n      \"path\": \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/manifest-rustc-x86_64-unknown-linux-gnu\",\n      \"pin\": null\n    },\n    {\n      \"path\": \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/manifest-rust-std-x86_64-unknown-linux-gnu\",\n      \"pin\": null\n    },\n    {\n      \"path\": \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/lib/rustlib/multirust-config.toml\",\n      \"pin\": null\n    }\n  ],\n  \"fixed\": [\n    {\n      \"path\": \"/usr/bin/python3.12\",\n      \"pin\": null\n    },\n    {\n      \"path\": \"/usr/bin/git\",\n      \"pin\": null\n    },\n    {\n      \"path\": \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustc\",\n      \"pin\": null\n    },\n    {\n      \"path\": \"/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/cargo\",\n      \"pin\": null\n    },\n    {\n      \"path\": \"/usr/bin/x86_64-linux-gnu-gcc-13\",\n      \"pin\": null\n    },\n    {\n      \"path\": \"/usr/bin/x86_64-linux-gnu-ld.bfd\",\n      \"pin\": null\n    },\n    {\n      \"path\": \"/usr/libexec/gcc/x86_64-linux-gnu/13/cc1\",\n      \"pin\": null\n    }\n  ],\n  \"scope\": \"Full listed installed Rust compiler/host std manifests plus named native toolchain inputs. Current OS/runtime beyond these listed files is not claimed hermetic; no package install or rustup invocation.\"\n}\n", {"bytes":13567,"sha256":"1252b8658c736d5409e21c387919a912f450ed1a4d8122d63104d00b9207e63e","git_blob":"3e2beefbe295e0d5341c876eeed2e0d865360e66"}),
    "build_profile": (b"\"\"\"Bind the installed exact compiler and declared host inputs without executing them.\"\"\"\nfrom pathlib import Path\nimport json\nimport os\nimport stat\nfrom byte_inputs import (SOURCE, require, check_time, raw_file, read_file, file_identity, stamp)\n\nPROFILE_BYTE_CAP = 2 * 1024 ** 3\n\n\ndef snapshot(deadline):\n    plan = json.loads(raw_file(SOURCE / \"TOOL_PLAN.json\", deadline))\n    toolroot = Path(plan[\"toolchain\"])\n    rows, objects, total = {}, {}, 0\n    for row in plan[\"manifests\"] + plan[\"fixed\"]:\n        require(file_identity(row[\"path\"], deadline) == row[\"pin\"], \"fixed_tool_or_manifest_identity\")\n    for name in plan[\"files\"]:\n        path = Path(name)\n        before = path.lstat()\n        resolved = path.resolve(strict=True)\n        require(resolved.is_relative_to(toolroot) or resolved.is_relative_to(\"/usr\"), \"declared_tool_target\")\n        link = os.readlink(path) if stat.S_ISLNK(before.st_mode) else None\n        if str(resolved) not in objects:\n            st = resolved.lstat()\n            require(st.st_size <= PROFILE_BYTE_CAP - total, \"compiler_profile_byte_cap\")\n            pin, _, metadata = read_file(resolved, deadline, single=False)\n            total += pin[\"bytes\"]\n            objects[str(resolved)] = {\"pin\": pin, \"metadata\": metadata}\n        require(stamp(path.lstat()) == stamp(before) and path.resolve(strict=True) == resolved,\n                \"compiler_alias_stable\")\n        rows[name] = {\"resolved\": str(resolved), \"link_target\": link, \"metadata\": list(stamp(before))}\n        check_time(deadline)\n    return {\"schema\": \"ndu.owner.compiler-profile.v1\", \"toolchain\": str(toolroot),\n            \"target\": plan[\"target\"], \"rows\": rows, \"objects\": objects, \"bytes\": total,\n            \"scope\": plan[\"scope\"], \"snapshot_executes_compiler\": False}\n", {"bytes":1778,"sha256":"a07a42939ba5567781128bdc78e203e4fb4a9544d0966b24521e2f2b2b38515e","git_blob":"6e6b62e24ac1bb67b50f9476056031d6167c3007"}),
}


class BoundFailure(RuntimeError):
    pass


def need(ok, rule):
    if not ok:
        raise BoundFailure(rule)


def check():
    need(time.monotonic() < DEADLINE, PHASE + "_absolute_deadline")


def charge(key, amount=1):
    check()
    cap = LIMITS.get(key)
    need(cap is None or amount <= cap - COUNTS[key], key + "_cap")
    COUNTS[key] += amount


def failure(code, exc):
    row = {"code": code, "type": type(exc).__name__, "message": str(exc)[:512]}
    if RESULT["first_error"] is None:
        RESULT["first_error"] = row
    if len(RESULT["errors"]) < LIMITS["errors"]:
        RESULT["errors"].append(row)
    else:
        RESULT["errors_truncated"] = True
    return row


def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def meta(path=None, fd=None):
    charge("metadata_calls")
    return os.fstat(fd) if fd is not None else os.lstat(path)


def safe_path(path):
    need(type(path) is str and path.startswith("/") and len(path) <= 4096
         and os.path.normpath(path) == path and ".." not in path.split("/")
         and all(32 <= ord(c) < 127 for c in path), "bounded_absolute_path")
    return path


def resolve(path):
    safe_path(path)
    todo, done, parents, links, steps = path.split("/")[1:], [], [], [], 0
    while todo:
        check()
        steps += 1
        need(steps <= LIMITS["path_components_per_resolution"],
             "path_resolution_component_cap")
        name = todo.pop(0)
        if name in ("", "."):
            continue
        if name == "..":
            need(done, "symlink_above_root")
            done.pop()
            continue
        probe = "/" + "/".join(done + [name])
        st = meta(probe)
        if stat.S_ISLNK(st.st_mode):
            need(len(links) < LIMITS["symlinks_per_resolution"],
                 "path_resolution_symlink_cap")
            charge("readlink_calls")
            target = os.readlink(probe)
            need(0 < len(target) <= 4096
                 and all(32 <= ord(c) < 127 for c in target), "bounded_link_text")
            need(stamp(meta(probe)) == stamp(st), "link_unchanged_during_resolution")
            links.append({"path": probe, "target": target, "metadata": stamp(st)})
            if target.startswith("/"):
                done = []
            todo = target.split("/") + todo
        else:
            if todo:
                need(stat.S_ISDIR(st.st_mode), "path_component_directory")
                parents.append([probe] + stamp(st)[:5])
            done.append(name)
            need(len(done) <= 64, "path_depth_cap")
    return "/" + "/".join(done), parents, links


def allowed_object(path):
    toolroot = PLAN["toolchain"]
    return path.startswith(toolroot + "/") or any(
        path.startswith(p) for p in (
            "/usr/bin/", "/usr/lib/python3.12/", "/usr/lib/gcc/",
            "/usr/lib/x86_64-linux-gnu/", "/usr/libexec/gcc/",
        ))


def alias(path):
    before = meta(safe_path(path))
    canonical, parents, links = resolve(path)
    need(allowed_object(canonical), "declared_object_target_scope")
    after = meta(path)
    need(stamp(before) == stamp(after), "alias_stable_during_resolution")
    target = next((r["target"] for r in links if r["path"] == path), None)
    return {"resolved": canonical, "link_target": target,
            "metadata": stamp(before), "parents": parents, "links": links}


def open_read(path):
    charge("open_attempts")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    OPEN_FDS.add(fd)
    COUNTS["opened_descriptors"] += 1
    return fd


def close_read(fd, primary=None):
    COUNTS["close_attempts"] += 1
    try:
        os.close(fd)
        COUNTS["closed_descriptors"] += 1
    except BaseException as exc:
        row = {"descriptor": fd, "type": type(exc).__name__, "message": str(exc)[:512]}
        if len(RESULT["close_errors"]) < 32:
            RESULT["close_errors"].append(row)
        if primary is None:
            raise
    finally:
        # A failed close has indeterminate FD state; do not retry a potentially reused FD.
        OPEN_FDS.discard(fd)


def read_block(fd, amount):
    check()
    need(1 <= amount <= LIMITS["file_block_bytes"], "read_block_bound")
    need(amount <= LIMITS["returned_bytes"] - COUNTS["returned_bytes"],
         "returned_byte_headroom")
    charge("requested_bytes", amount)
    charge("read_calls")
    data = os.read(fd, amount)
    COUNTS["returned_bytes"] += len(data)
    need(len(data) <= amount, "actual_read_bound")
    return data


def full_hash(path, limit=512 << 20):
    check()
    before = meta(path)
    need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= min(limit, LIMITS["file_bytes"]),
         "ordinary_bounded_object")
    canonical, _, _ = resolve(path)
    need(canonical == path and allowed_object(path), "canonical_hash_object")
    fd, primary = open_read(path), None
    digest, total = hashlib.sha256(), 0
    try:
        need(stamp(meta(fd=fd)) == stamp(before), "opened_object_identity")
        while total < before.st_size:
            data = read_block(fd, min(1 << 20, before.st_size - total))
            need(data, "premature_object_eof")
            digest.update(data)
            total += len(data)
        need(read_block(fd, 1) == b"", "complete_object_eof")
        need(stamp(meta(fd=fd)) == stamp(before), "read_object_identity")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        close_read(fd, primary)
    need(stamp(meta(path)) == stamp(before), "after_object_identity")
    COUNTS["full_hashes_completed"] += 1
    COUNTS["full_hash_bytes"] += total
    return {"pin": {"bytes": total, "sha256": digest.hexdigest()},
            "metadata": stamp(before)}


def small_read(path, cap):
    check()
    fd, primary = open_read(path), None
    chunks, total = [], 0
    try:
        before = meta(fd=fd)
        need(stat.S_ISREG(before.st_mode), "ordinary_kernel_observation_file")
        while True:
            data = read_block(fd, min(64 << 10, cap - total))
            if not data:
                break
            chunks.append(data)
            total += len(data)
            need(total < cap, "small_file_cap_reached_without_proven_eof:" + path)
        after = meta(fd=fd)
        need(stamp(before)[:5] == stamp(after)[:5], "kernel_file_open_identity")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        close_read(fd, primary)
    raw = b"".join(chunks)
    return {"pin": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
            "raw": raw.decode("ascii", "strict")}


def observe_named(path, require_single=False, require_canonical=False, limit=512 << 20):
    before = alias(path)
    if require_canonical:
        need(before["resolved"] == path, "snapshot_direct_path_must_be_canonical")
    existing = RESULT["aliases_before"].get(path)
    need(existing is None or existing == before, "same_named_alias_between_uses")
    if existing is None:
        need(len(RESULT["aliases_before"]) < LIMITS["aliases"], "alias_count_cap")
        RESULT["aliases_before"][path] = before
    canonical = before["resolved"]
    if canonical not in RESULT["objects_before"]:
        need(len(RESULT["objects_before"]) < LIMITS["unique_objects"], "object_count_cap")
        RESULT["objects_before"][canonical] = full_hash(canonical, limit)
    row = RESULT["objects_before"][canonical]
    need(row["pin"]["bytes"] <= limit, "named_object_size_bound")
    if require_single:
        need(row["metadata"][5] == 1, "original_single_link_object_contract")
    need(stamp(meta(canonical)) == row["metadata"], "cached_object_metadata_stable")
    need(alias(path) == before, "named_alias_after_full_read")
    return row


def optional(label, call):
    try:
        return call()
    except BoundFailure:
        raise
    except Exception as exc:
        failure(label, exc)
        return None


def validate_templates():
    global PLAN, ORIGINAL
    for name, (raw, expected) in TEMPLATES.items():
        actual = {
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(
                b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw,
                usedforsecurity=False).hexdigest(),
        }
        need(actual == expected, "exact_embedded_template:" + name)
        RESULT["input_templates"][name] = actual
    ORIGINAL = json.loads(TEMPLATES["original_tool_plan"][0])
    PLAN = json.loads(TEMPLATES["desktop_tool_plan"][0])
    need(set(ORIGINAL) == set(PLAN) and PLAN["schema"] ==
         "ndu.owner.compiler-profile-plan.v1", "exact_plan_fields")
    need(len(PLAN["files"]) == len(set(PLAN["files"])) == 97
         and len(PLAN["manifests"]) == 5 and len(PLAN["fixed"]) == 7,
         "unchanged_97_files_five_manifests_seven_fixed")
    for key in ("schema", "toolchain", "version", "target", "files", "scope"):
        need(PLAN[key] == ORIGINAL[key], "unchanged_original_plan:" + key)
    for kind in ("manifests", "fixed"):
        for i, (old, new) in enumerate(zip(ORIGINAL[kind], PLAN[kind])):
            wanted = "/usr/bin/python3.12" if kind == "fixed" and i == 0 else old["path"]
            need(set(new) == {"path", "pin"} and new["path"] == wanted
                 and new["pin"] is None, "only_desktop_python_path_and_unfilled_pins")
    need(ORIGINAL["fixed"][0]["path"] == "/usr/bin/python3.14",
         "original_python314_history")
    for path in PLAN["files"] + [r["path"] for r in PLAN["manifests"] + PLAN["fixed"]]:
        safe_path(path)
    RESULT["source_provenance"] = {
        "split_host_blob": "8df226e8b69bd8bf7d435a0b60e912b9b1d28b51",
        "original_owner_runtime_history_only_blob": "f8b9642239552eb2be883e36588da5d741766a27",
        "metadata_contract_byte_inputs_blob": "b856e743fecbbd44efefabc91c91bb2e593d21df",
        "prior_desktop_inventory_commit_history_only": "d8cb89c37ec59ec05483326d36bb6555164457f9",
        "old_hashes_reused_as_current_evidence": False,
    }
    RESULT["prefix"].append("all_embedded_templates_exact_pinned")


def import_role_modules():
    # Standard-library imports only. Do not call ctypes functions or load a soname.
    import ctypes
    import ctypes._endian
    import zlib
    import pyexpat
    MODULES.update({
        "ctypes": ctypes, "ctypes._endian": ctypes._endian,
        "_ctypes": sys.modules.get("_ctypes"), "_hashlib": sys.modules.get("_hashlib"),
        "zlib": zlib, "pyexpat": pyexpat,
    })
    RESULT["standard_library_imports"] = {
        name: {"file": getattr(module, "__file__", None),
               "cached": getattr(module, "__cached__", None)}
        for name, module in MODULES.items()
    }
    for module in MODULES.values():
        path = getattr(module, "__file__", None)
        if path is not None:
            safe_path(path)
            need(path.startswith("/usr/lib/python3.12/"), "actual_stdlib_module_scope")
    RESULT["prefix"].append("standard_library_role_imports_complete")


def library_family(base, role):
    wanted = SONAMES[role].split(".so", 1)[0] + ".so"
    if role == "loader":
        return base == SONAMES[role]
    return re.fullmatch(re.escape(wanted) + r"\.[0-9]+(?:\.[0-9]+)*", base) is not None


def maps_sample():
    sampled = small_read("/proc/self/maps", LIMITS["maps_bytes_per_sample"])
    lines = sampled.pop("raw").splitlines()
    need(len(lines) <= 4096 and all(len(s) <= 4096 for s in lines), "maps_line_cap")
    relevant, paths = [], set()
    for line in lines:
        fields = line.split(None, 5)
        if len(fields) < 6:
            continue
        path = fields[5]
        deleted = path.endswith(" (deleted)")
        unmarked = path[:-10] if deleted else path
        base = os.path.basename(unmarked)
        matched = (base == "python3.12"
                   or base.startswith("_ctypes.cpython-312-")
                   or base.startswith("_hashlib.cpython-312-")
                   or any(library_family(base, role) for role in SONAMES))
        if matched:
            safe_path(unmarked)
            need(not deleted, "required_runtime_mapping_deleted")
            paths.add(unmarked)
            relevant.append(line)
    need(len(paths) <= 128 and len(relevant) <= 512, "relevant_maps_family_cap")
    sampled.update({"observed_unix_ns": time.time_ns(), "total_lines": len(lines),
                    "matching_paths": sorted(paths), "matching_lines": relevant,
                    "scope": "Exact bounded Python, ctypes, hashlib, loader and named library families"})
    return sampled


def role_candidate(role, mapped):
    if role == "python":
        return "/usr/bin/python3.12", {"source": "actual_sys_executable", "reported": sys.executable}
    module_fields = {
        "ctypes_init_py": ("ctypes", "__file__"),
        "ctypes_init_pyc": ("ctypes", "__cached__"),
        "ctypes_endian_pyc": ("ctypes._endian", "__cached__"),
        "ctypes_endian_py": ("ctypes._endian", "__file__"),
        "ctypes_extension": ("_ctypes", "__file__"),
        "hashlib_extension": ("_hashlib", "__file__"),
    }
    if role in module_fields:
        module_name, field = module_fields[role]
        path = getattr(MODULES.get(module_name), field, None)
        return path, {"source": "imported_stdlib_attribute",
                      "module": module_name, "attribute": field, "reported": path,
                      "cache_attribute_proves_cache_was_used": False}
    candidates = sorted(p for p in mapped if library_family(os.path.basename(p), role))
    need(len(candidates) <= 1, "ambiguous_current_mapping:" + role)
    if candidates:
        return candidates[0], {"source": "actual_proc_self_maps", "mapped": True,
                               "candidates": candidates}
    # Exact ABI sonames, never a guessed release suffix or a directory scan.
    path = LIBDIR + "/" + SONAMES[role]
    return path, {"source": "fixed_abi_soname_canonical_resolution",
                  "mapped": False, "soname": SONAMES[role], "candidate": path,
                  "scope": "Installed named object; not a claim that CPython loaded it"}


def observe_roles(mapped):
    for role in ROLE_NAMES:
        check()
        candidate, evidence = role_candidate(role, mapped)
        evidence["candidate"] = candidate
        RESULT["owner_roles"][role] = None
        RESULT["owner_role_evidence"][role] = evidence
        try:
            if candidate is None:
                raise FileNotFoundError("Imported module supplies no path for " + role)
            safe_path(candidate)
            need(candidate.startswith(("/usr/", "/lib/", "/lib64/")), "runtime_role_system_scope")
            seen = observe_named(candidate, require_single=True, limit=32 << 20)
            need(0 < seen["pin"]["bytes"] <= 32 << 20, "owner_role_32MiB_pin_bound")
            canonical = RESULT["aliases_before"][candidate]["resolved"]
            need(canonical not in {p for p in RESULT["owner_roles"].values() if p},
                 "fifteen_distinct_role_objects")
            if role == "python":
                need(canonical == "/usr/bin/python3.12", "fixed_python_canonical_role")
            RESULT["owner_roles"][role] = canonical
            evidence.update({"status": "observed", "path": canonical,
                             "pin": seen["pin"], "metadata": seen["metadata"]})
        except FileNotFoundError as exc:
            evidence.update({"status": "missing", "missing_at": getattr(exc, "filename", None),
                             "absence_observed_unix_ns": time.time_ns()})
            RESULT["missing_owner_roles"].append(role)
            failure("owner_role_missing:" + role, exc)
        except BoundFailure:
            raise
        except Exception as exc:
            evidence["status"] = "failed"
            failure("owner_role_failed:" + role, exc)
    RESULT["prefix"].append("all_fifteen_owner_roles_attempted")


def unescape_mount(value):
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), value)


def capacity_sample():
    sampled_at = time.time_ns()
    charge("statvfs_calls")
    st = os.statvfs("/dev/shm")
    shm = {
        "path": "/dev/shm", "observed_unix_ns": sampled_at,
        "metadata": stamp(meta("/dev/shm")),
        "block_size": st.f_bsize, "fragment_size": st.f_frsize,
        "total_bytes": st.f_blocks * st.f_frsize,
        "free_bytes": st.f_bfree * st.f_frsize,
        "available_bytes": st.f_bavail * st.f_frsize,
        "total_inodes": st.f_files, "free_inodes": st.f_ffree,
        "available_inodes": st.f_favail, "flags": st.f_flag,
        "resource_reservation": False,
    }
    mem = small_read("/proc/meminfo", 64 << 10)
    chosen = {}
    for line in mem["raw"].splitlines():
        parts = line.split()
        if parts and parts[0] in ("MemAvailable:", "MemTotal:", "SwapTotal:", "SwapFree:"):
            need(len(parts) == 3 and parts[2] == "kB" and parts[1].isdigit(),
                 "meminfo_value_format")
            chosen[parts[0][:-1]] = int(parts[1]) * 1024
    need(set(chosen) == {"MemAvailable", "MemTotal", "SwapTotal", "SwapFree"},
         "required_current_memory_fields")
    mem["selected_bytes"] = chosen
    mounts = small_read("/proc/self/mountinfo", LIMITS["mountinfo_bytes_per_sample"])
    mount_lines = mounts["raw"].splitlines()
    need(len(mount_lines) <= 4096 and all(len(s) <= 8192 for s in mount_lines),
         "mountinfo_line_cap")
    cgroup_mounts, shm_mounts = [], []
    for line in mount_lines:
        left, separator, right = line.partition(" - ")
        need(separator, "mountinfo_separator")
        fields, tail = left.split(), right.split()
        need(len(fields) >= 6 and len(tail) >= 3, "mountinfo_field_count")
        root, point = unescape_mount(fields[3]), unescape_mount(fields[4])
        if point == "/dev/shm":
            shm_mounts.append({"root": root, "mountpoint": point,
                               "filesystem": tail[0], "line": line})
        if tail[0] == "cgroup2":
            cgroup_mounts.append({"root": root, "mountpoint": point, "line": line})
    need(len(shm_mounts) == 1, "one_observed_dev_shm_mount")
    shm["mount"] = shm_mounts[0]
    member = small_read("/proc/self/cgroup", 64 << 10)
    entries = member["raw"].splitlines()
    need(len(entries) <= 64, "self_cgroup_entry_cap")
    unified = [line.split(":", 2)[2] for line in entries if line.startswith("0::")]
    group = {"membership": member, "mounts": cgroup_mounts, "ancestors": [],
             "complete": False, "resource_reservation": False}
    if len(unified) != 1:
        group["status"] = "no_unique_cgroup_v2_membership"
        return {"observed_unix_ns": sampled_at, "dev_shm": shm, "meminfo": mem,
                "mountinfo": mounts, "cgroup": group}
    member_path = safe_path(unified[0])
    choices = []
    for mount in cgroup_mounts:
        root, point = safe_path(mount["root"]), safe_path(mount["mountpoint"])
        if member_path == root or member_path.startswith(root.rstrip("/") + "/"):
            choices.append(mount)
    if not choices:
        group["status"] = "no_cgroup2_mount_covering_current_membership"
        return {"observed_unix_ns": sampled_at, "dev_shm": shm, "meminfo": mem,
                "mountinfo": mounts, "cgroup": group}
    longest = max(len(m["root"]) for m in choices)
    choices = [m for m in choices if len(m["root"]) == longest]
    need(len(choices) == 1, "unambiguous_current_cgroup_mount")
    mount = choices[0]
    point, root = mount["mountpoint"], mount["root"]
    current = point.rstrip("/") + "/" + member_path[len(root):].lstrip("/")
    current = safe_path(os.path.normpath(current))
    need(current == point or current.startswith(point.rstrip("/") + "/"),
         "current_cgroup_mount_containment")
    group.update({"membership_path": member_path, "selected_mount": mount,
                  "current_directory": current})
    for _ in range(LIMITS["cgroup_ancestors"]):
        check()
        before = meta(current)
        need(stat.S_ISDIR(before.st_mode), "current_cgroup_directory")
        row = {"path": current, "directory_identity": stamp(before)[:5], "files": {}}
        group["ancestors"].append(row)
        for leaf in ("memory.current", "memory.max", "memory.high",
                     "memory.swap.current", "memory.swap.max",
                     "memory.events", "memory.events.local"):
            path = current + "/" + leaf
            try:
                row["files"][leaf] = small_read(path, 4096)
            except FileNotFoundError:
                row["files"][leaf] = {"missing": True}
        need(stamp(meta(current))[:5] == row["directory_identity"],
             "cgroup_ancestor_directory_stable")
        if current == point:
            group["complete"] = True
            group["status"] = "complete_current_v2_ancestry"
            break
        current = os.path.dirname(current)
        need(current == point or current.startswith(point.rstrip("/") + "/"),
             "cgroup_ancestor_mount_containment")
    if not group["complete"]:
        group["status"] = "ancestry_exceeds_sixteen"
    finite_limits, headroom = [], []
    for row in group["ancestors"]:
        values = row["files"]
        limit = values["memory.max"].get("raw", "").strip()
        used = values["memory.current"].get("raw", "").strip()
        if limit.isdigit():
            finite_limits.append(int(limit))
            if used.isdigit():
                headroom.append(max(0, int(limit) - int(used)))
    group["minimum_finite_memory_max_bytes"] = min(finite_limits) if finite_limits else None
    group["minimum_observed_memory_headroom_bytes"] = min(headroom) if headroom else None
    group["scope"] = "Visible current cgroup-v2 ancestry only; values are time-local and unreserved"
    return {"observed_unix_ns": sampled_at, "dev_shm": shm, "meminfo": mem,
            "mountinfo": mounts, "cgroup": group}


def alarm_handler(_signal, _frame):
    raise BoundFailure(PHASE + "_wall_alarm")


def configure_process():
    need(sys.executable == "/usr/bin/python3.12"
         and tuple(sys.version_info[:2]) == (3, 12)
         and sys.implementation.name == "cpython"
         and sys.flags.isolated == 1 and sys.flags.no_site == 1
         and sys.dont_write_bytecode and sys.flags.optimize == 0,
         "fixed_isolated_cpython312_I_S_B")
    need(len(sys.argv) == 1, "no_external_data_arguments")
    actual = os.uname()
    need(actual.machine == "x86_64", "desktop_x86_64")
    RESULT["identity"] = {
        "hostname": actual.nodename, "machine": actual.machine,
        "kernel": actual.release, "uid": os.getuid(), "gid": os.getgid(),
        "python_executable": sys.executable, "control_version": sys.version,
        "observed_unix_ns": time.time_ns(),
    }
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    wanted = min(LIMITS["address_space_bytes"], soft) if soft >= 0 else LIMITS["address_space_bytes"]
    resource.setrlimit(resource.RLIMIT_AS, (wanted, hard))
    resource.setrlimit(resource.RLIMIT_CORE, (0, resource.getrlimit(resource.RLIMIT_CORE)[1]))
    RESULT["process_address_space_limit"] = list(resource.getrlimit(resource.RLIMIT_AS))
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, DEADLINE - time.monotonic()))


def observe_compiler():
    profile = {
        "schema": "ndu.owner.compiler-profile.v1", "toolchain": PLAN["toolchain"],
        "target": PLAN["target"], "rows": {}, "objects": {}, "bytes": 0,
        "scope": PLAN["scope"], "snapshot_executes_compiler": False,
    }
    RESULT["compiler_profile"] = profile
    RESULT["manifest_and_fixed_observations"] = []
    for kind in ("manifests", "fixed"):
        for i, row in enumerate(PLAN[kind]):
            observed = optional(kind + ":" + row["path"],
                lambda row=row: observe_named(row["path"], True, True))
            evidence = {"kind": kind, "path": row["path"], "current": observed,
                        "historical_path": ORIGINAL[kind][i]["path"],
                        "historical_pin": ORIGINAL[kind][i]["pin"]}
            if observed is not None:
                row["pin"] = observed["pin"]
                evidence["bytes_equal_historical_pin"] = observed["pin"] == ORIGINAL[kind][i]["pin"]
            RESULT["manifest_and_fixed_observations"].append(evidence)
    RESULT["prefix"].append("five_manifests_and_seven_fixed_paths_attempted")
    for name in PLAN["files"]:
        observed = optional("compiler_file:" + name, lambda name=name: observe_named(name))
        if observed is None:
            continue
        alias_row = RESULT["aliases_before"][name]
        profile["rows"][name] = {k: alias_row[k] for k in ("resolved", "link_target", "metadata")}
        canonical = alias_row["resolved"]
        if canonical not in profile["objects"]:
            profile["objects"][canonical] = observed
            profile["bytes"] += observed["pin"]["bytes"]
    RESULT["prefix"].append("ninety_seven_compiler_paths_attempted")
    for path, before in list(RESULT["objects_before"].items()):
        after = full_hash(path, before["pin"]["bytes"])
        RESULT["objects_after"][path] = after
        need(after == before, "second_complete_hash_and_metadata_equal:" + path)
    RESULT["prefix"].append("all_observed_objects_full_hashed_twice")


def final_checks():
    RESULT["capacity_after"] = capacity_sample()
    RESULT["maps_after"] = maps_sample()
    before_group = RESULT.get("capacity_before", {}).get("cgroup", {})
    after_group = RESULT["capacity_after"]["cgroup"]
    need(before_group.get("membership", {}).get("raw") ==
         after_group.get("membership", {}).get("raw"), "current_cgroup_membership_unchanged")
    if RESULT.get("maps_before") is not None:
        need(RESULT["maps_after"]["matching_paths"] == RESULT["maps_before"]["matching_paths"],
             "current_runtime_map_path_family_unchanged")
    for path, before in list(RESULT["aliases_before"].items()):
        after = alias(path)
        RESULT["aliases_after"][path] = after
        need(after == before, "global_after_alias_identity:" + path)
    for path, before in list(RESULT["objects_before"].items()):
        need(stamp(meta(path)) == before["metadata"], "global_after_object_metadata:" + path)
    for role in RESULT["missing_owner_roles"]:
        evidence = RESULT["owner_role_evidence"][role]
        candidate = evidence["candidate"]
        if candidate is None:
            module = MODULES[evidence["module"]]
            need(getattr(module, evidence["attribute"], None) is None,
                 "missing_role_attribute_unchanged:" + role)
            evidence["absence_confirmed_after"] = True
            continue
        try:
            alias(candidate)
        except FileNotFoundError as exc:
            evidence["absence_confirmed_after"] = True
            evidence["after_missing_at"] = getattr(exc, "filename", None)
            evidence["after_absence_unix_ns"] = time.time_ns()
        else:
            raise BoundFailure("missing_owner_role_appeared:" + role)
    RESULT["prefix"].append("final_resources_aliases_objects_and_absences_observed")
    RESULT["final_checks_complete"] = True


def raw_document(name, value):
    raw = (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
    need(len(raw) <= 1 << 20, "individual_profile_json_cap:" + name)
    RESULT[name] = value
    RESULT[name + "_raw"] = raw.decode("ascii")
    RESULT[name + "_pin"] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def describe_output():
    RESULT["all_observed_objects_full_hash_stable"] = (
        bool(RESULT["objects_before"])
        and RESULT["objects_before"] == RESULT["objects_after"]
        and RESULT["aliases_before"] == RESULT["aliases_after"]
    )
    profile = RESULT.get("compiler_profile")
    RESULT["compiler_profile_complete"] = (
        profile is not None and len(profile["rows"]) == 97
        and RESULT["all_observed_objects_full_hash_stable"]
    )
    RESULT["tool_plan_complete"] = (
        PLAN is not None and all(row["pin"] is not None
        for row in PLAN["manifests"] + PLAN["fixed"])
        and RESULT["all_observed_objects_full_hash_stable"]
    )
    roles = RESULT["owner_roles"]
    RESULT["owner_runtime_complete"] = (
        set(roles) == set(ROLE_NAMES) and all(type(p) is str for p in roles.values())
        and len(set(roles.values())) == 15
        and RESULT["all_observed_objects_full_hash_stable"]
    )
    if PLAN is not None:
        raw_document("tool_plan", PLAN)
    if profile is not None:
        raw_document("compiler_profile", profile)
    files = {p: RESULT["objects_before"][p]["pin"] for p in roles.values()
             if p is not None and p in RESULT["objects_before"]}
    runtime = {
        "schema": "hepta.minilm.desktop-owner7-runtime.v1",
        "host_alias": "desktop", "files": files,
        "scope": ("Fresh full hashes of available current desktop objects for the "
                  "original fifteen Owner role names. Completeness and absence evidence "
                  "are in the observation; no entire-runtime or ROG identity claim."),
    }
    raw_document("owner_runtime", runtime)
    missing = RESULT["missing_owner_roles"]
    permitted_adaptation = {"ctypes_init_pyc", "ctypes_endian_pyc", "libzstd"}
    RESULT["compatible_descriptor_adaptation"] = {
        "required": bool(missing), "missing_roles": list(missing),
        "source_changed": False, "installed_or_fabricated": False,
        "original_split_host_accepts_this_role_set": RESULT["owner_runtime_complete"],
        "instruction": (
            "Preserve the original split_host source. If any of the two ctypes cache "
            "roles or libzstd is genuinely absent on CPython 3.12, a new desktop-only "
            "descriptor version must bind its explicit observed absence, retain all "
            "fifteen role names with null only for those evidenced absent roles, and "
            "derive the runtime files set and count from non-null observed paths. "
            "Before/after checks must recheck those exact absent candidates or absent "
            "module attributes. ROG retains its original fifteen required paths. "
            "Other missing roles remain blockers. Do not invent a pin, install a "
            "package, create pyc files, or treat an unobserved path as compatible."
        ) if missing else None,
        "missing_roles_with_described_adaptation": sorted(set(missing) & permitted_adaptation),
        "other_missing_roles_blocking": sorted(set(missing) - permitted_adaptation),
    }
    resources_complete = all(
        RESULT.get(key, {}).get("cgroup", {}).get("complete") is True
        for key in ("capacity_before", "capacity_after"))
    RESULT["resource_observations_complete"] = resources_complete
    if not resources_complete and RESULT["first_error"] is None:
        failure("resource_observation", BoundFailure("complete_visible_cgroup_v2_ancestry_required"))
    passed = (RESULT["work_complete"] and RESULT["final_checks_complete"]
              and RESULT["compiler_profile_complete"] and RESULT["tool_plan_complete"]
              and RESULT["owner_runtime_complete"] and resources_complete
              and RESULT["first_error"] is None and not RESULT["close_errors"])
    RESULT["observation_complete"] = passed
    RESULT["pending_ready"] = {
        "ready": False, "eligible_for_Root_acceptance": passed,
        "status": "pending_Root_acceptance" if passed else "incomplete_or_incompatible",
        "requires": ["Root accepts complete original H stdout and exit status",
                     "Root binds observation H and exact result bytes",
                     "Root publishes newly observed descriptor and profile pins"],
    }
    identity = RESULT.get("identity", {})
    RESULT["host_epoch_proposal"] = {
        "ready": False, "host_alias": "desktop",
        "hostname": identity.get("hostname"), "machine": identity.get("machine"),
        "control_version": identity.get("control_version"),
        "tool_plan_pin": RESULT.get("tool_plan_pin"),
        "compiler_profile_pin": RESULT.get("compiler_profile_pin"),
        "owner_runtime_pin": RESULT.get("owner_runtime_pin"),
        "owner_roles": roles, "observation_H": None, "observation_result_pin": None,
    }
    RESULT["actual_counts"] = dict(COUNTS)
    RESULT["elapsed_seconds"] = time.monotonic() - START
    RESULT["process_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    RESULT["open_descriptors_remaining"] = None if RESULT["close_errors"] else len(OPEN_FDS)
    RESULT["stdout_delivery"] = "Only outer H can confirm complete delivery of this JSON."
    return passed


def main():
    global PHASE, DEADLINE
    try:
        configure_process()
        validate_templates()
        RESULT["capacity_before"] = capacity_sample()
        import_role_modules()
        RESULT["maps_before"] = maps_sample()
        observe_roles(RESULT["maps_before"]["matching_paths"])
        observe_compiler()
        RESULT["work_complete"] = True
    except BaseException as exc:
        failure("work", exc)
    finally:
        PHASE, DEADLINE = "final", START + 470.0
        try:
            signal.signal(signal.SIGALRM, alarm_handler)
            signal.setitimer(signal.ITIMER_REAL, max(0.001, DEADLINE - time.monotonic()))
            if PLAN is not None and MODULES:
                final_checks()
        except BaseException as exc:
            failure("final", exc)
        for fd in tuple(OPEN_FDS):
            try:
                close_read(fd)
            except BaseException as exc:
                failure("final_close", exc)
    try:
        passed = describe_output()
    except BaseException as exc:
        failure("describe_output", exc)
        RESULT["observation_complete"] = False
        RESULT["pending_ready"] = {"ready": False, "eligible_for_Root_acceptance": False,
                                   "status": "report_finalization_failed"}
        RESULT["actual_counts"] = dict(COUNTS)
        passed = False
    raw = (json.dumps(RESULT, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
    if len(raw) > LIMITS["stdout_bytes"]:
        failure("stdout_cap", BoundFailure("complete_report_exceeds_stdout_cap"))
        # Preserve the status and completed counts; never label this bounded fallback complete.
        raw = (json.dumps({
            "schema": RESULT["schema"], "ready": False, "observation_complete": False,
            "prefix": RESULT["prefix"], "first_error": RESULT["first_error"],
            "errors": RESULT["errors"], "close_errors": RESULT["close_errors"],
            "actual_counts": COUNTS, "full_report_bytes": len(raw),
            "stdout_cap_exceeded": True,
        }, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
        passed = False
    try:
        offset = 0
        while offset < len(raw):
            check()
            count = os.write(1, raw[offset:offset + (64 << 10)])
            need(count > 0, "stdout_write_progress")
            offset += count
        signal.setitimer(signal.ITIMER_REAL, 0)
    except BaseException:
        raise SystemExit(3)
    raise SystemExit(0 if passed else 2)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as exc:
        # Only failures before any stdout write reach this fallback.
        signal.setitimer(signal.ITIMER_REAL, 0)
        failure("fatal_before_output", exc)
        try:
            minimal = {"schema": RESULT["schema"], "ready": False,
                       "observation_complete": False, "prefix": RESULT["prefix"],
                       "first_error": RESULT["first_error"], "close_errors": RESULT["close_errors"],
                       "actual_counts": COUNTS}
            raw = (json.dumps(minimal, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
            offset = 0
            while offset < len(raw):
                count = os.write(1, raw[offset:])
                if count <= 0:
                    raise SystemExit(3)
                offset += count
        except BaseException:
            raise SystemExit(3)
        raise SystemExit(2)
