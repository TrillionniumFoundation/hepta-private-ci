# Fixed offline jieba qualification — predeclared, not executed

1. Run the unchanged candidate parser, OfficialWheels.record fixed-sdist branch, and LoadedClosure distribution/close methods in one normal H process, after source/runtime/publication admission.
2. Exactly 36 cases / 36 named verdicts: parser 15 (1 accept,14 reject), transport 8 (1 accept,7 reject), local closure 13 (2 accept,11 reject). Total 4 accept / 32 reject.
3. Parser literal and malformed fixtures cover traversal, absolute/wrong-root/backslash names, duplicate/file-parent paths, symlink/hardlink, device/PAX types, checksum, file cap, missing terminator and nonzero padding.
4. One acceptance consumes the actual complete official 19214172 B archive via the real record method with an in-memory HTTP response. Exact original SHA is never patched or replaced.
5. Transport negatives cover fixed version, past deadline, 256-request limit, cumulative 5 GiB limit, exact Content-Length, full SHA and extra response byte. Exactly 5 fake opener calls; no DNS/socket/TLS or external HTTP occurs.
6. Transport response bodies account for 58691092 simulated body bytes; the extra-body case additionally returns one EOF-check byte. These are fixture work, not actual network wire.
7. Full official package fixture: 54 regular files / 38261173 B copied from the verified archive without extractall, import, pickle load, setup/build/install or tokenization. Every member is checked again before writing.
8. Successes verify all 54 source members, separate local metadata, close identity, and reuse of the already attested cache with fetch=False.
9. Negatives verify changed Python/data bytes, missing data, parent symlink, wrong local Name/Version, added dependency, non-pure WHEEL, corrupt local RECORD hash, uncached post-network-close distribution and changed metadata at close.
10. Local installed metadata is synthetic fixture data, not a claim about the failed Colab installation. No full LoadedClosure.observe, ABI, runtime import or model claim follows.
11. Fixture code/data are restored by finally after each mutation. Complete case rows, first unexpected failure, partial outputs, source/member identities and actual process streams remain saved; no automatic retry.
12. Runtime is the existing CPython 3.14.4 executable, -I -S -B and a new empty -X pycache_prefix. A metadata-only preparation binds actual runtime source/native files; final run verifies before candidate import and again before success.
13. Proposed unique qualification: H 120 s, internal alarm 100 s, 512 MiB, CPU 100%, owned output at most 64 MiB plus fixed source input read-only. No Colab allocation, child process, network, model or Torch import.
14. RUNNER admits exactly the frozen source files, official archive and runtime identities and the real root publication receipt; unknown/extra module files fail final closure. Keep candidate/inputs immutable.
15. No earlier failed cloud job is resubmitted; original source/pub/freeze/rejection and real child wait are retained separately. Actual H terminal/dual EOF must be collected by the caller, never inferred from a planned exit.
