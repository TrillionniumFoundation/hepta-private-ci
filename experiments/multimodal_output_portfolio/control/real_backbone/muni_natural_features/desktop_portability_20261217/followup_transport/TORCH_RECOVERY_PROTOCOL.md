# Explicit recovery of the original desktop Torch wheel transfer

Candidate for independent/root review; not launched, AST-parsed or imported by
this author. This is a new bounded data transport after the original dependency
plan's authoritative terminal failure. It does not repeat that plan, create a
venv, call pip, install packages or execute science.

Original root-reported job:1a28643a517-774e-35d2, original plan source
b43d9bd8025ad0aade2945ec7ceee7948d4cdf9f/runtime5425a96daf1d83f4def0b57ba0f9e67cef726b2c.
It actually ran; those sources must never be called unexecuted or overwritten.
The final failed receipt, not its earlier stdout hash, is3479B/SHA256
3079f23761b67bae0fc37cd74d19b62b6a8cab824686e93c3133135a1b6299b8.
The new source requires that exact complete=false receipt and absence of every
original command group before reading the observed prefix.

The sole source prefix is:
 /home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/dependencies_plan/tmp/pip-unpack-7y59y0wq/torch-2.14.1+cpu-cp312-cp312-manylinux_2_28_x86_64.whl
Actual root h.file_info:67880960B/SHA256
70faaf543f0e33da8107eb4242fd179e4faf0f7be2bd8f5ee167ca1542485133.
The other observed duplicate tmp/tmpl74vopcv is not touched. The prefix is copied
into a new task-owned output, checked against that exact SHA, and never modified.

Full official URL and SHA remain the old289f CPU lock's exact Torch wheel:
https://download-r2.pytorch.org/whl/cpu/torch-2.14.1%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl
SHA2565a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f.
Normal public HTTPS Range206 only; no auth, netrc, proxy or cookies. HTTP200 on
a resumed range is rejected rather than quietly restarting the download.
Fresh independent requests retain the exact offset, Content-Range and total
checks. Public redirects are bounded5 per range and never receive credentials.

## Frozen resource and restart contract

Prospective key:ndu-natural36-desktop-torch-wheel-recovery-20261217-v1.
New output: taskroot/torch_wheel_recovery_v1/, create-only.
Use a new followup-input directory for this helper and runtime67b78e9bdd7324b669fcddb787302b5ef1af2e93.
Do not replace any source file of the original running/completed request.

One ordinary command, after source review and publication:
 /usr/bin/python3 -I -B -u <new-followup-inputs>/recover_torch_wheel.py
Normal H: outer1830s, MemoryMax512MiB, CPU100%, nice15.
Inner whole1800s, actual one-core affinity, no AS/file-limit changes.
The intact wheel must fit the normal inherited RLIMIT_FSIZE and256MiB bound.
Observed67.88MB/348.75s is about0.195MB/s; the remaining roughly128MB indicated by
the rounded196.3MB pip message would take about11min at that rate.30min is a
prospective transport allowance, not an alteration of scientific300s.

Each range is at most2MiB. Max132 logical range attempts, each at most6 ordinary
HTTP requests including redirects. Max3 resumptions for declared transient
network/5xx failures inside this one operation; no auth/4xx retry, no new H
request identity and no file rollback. Socket timeout<=30s with remaining-wall
checks at each request/read. The outer1830s covers a final blocked socket; an
outer termination can leave only partial bytes and no final receipt, never a
success. Preparation is not a cloud profile/file-size workaround.

On completion, independently rehash the saved full wheel and original prefix.
Only after the full fixed SHA matches may stdlib zipfile read the actual bounded
METADATA; Name=torch and Version=2.14.1+cpu must match. Save the raw METADATA.
No Torch module is imported. Root can subsequently finish dependency resolution
using this verified local wheel and the already-created venv, instead of
repeating the failed large remote wheel download or the original whole plan.

Keep every failure, range record and new partial. A failure receipt explicitly
distinguishes the streamed confirmed prefix hash from an independent full-file
rehash. Final receipt plus actual process exit/deadline are authoritative; a
pre-final stdout receipt hash can become obsolete after a late-failure rewrite.
The original36-plan scientific protocol and120/300/360s admission/science
budgets remain untouched.
