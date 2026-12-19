# Joint subtree v1: real first-prompt output-cap failure

Frozen source commit 2c2b6be6c8d313961e2e03cae59803c21911af8d. The source stager job 1a2867f4ae0-774e-39ba actually succeeded (exit0), verified all11 source files165462B and retained the original stage receipt.

Calculation job 1a2867fe94b-774e-39c5, request digest f3f5130379859d79d8705c01d6e5c06e401d083e9f06eae87dde03f3ff7f4875, actually failed exit1 after whole0.437264542s. It loaded the seven pinned modules, then the first prompt's report exceeded the existing64KiB serializer cap at tighten_joint_subtree.py242 -> tighten_ttt_pairs.py76. No prompt was published, no final numerical result or completed448-interface cohort exists. The frozen prior.encoded already uses compact separators; indentation is not the cause.

The original started/child/parent receipts, stage receipt, final inventory, and empty child stdout/stderr are fully recovered. All seven originals were byte/SHA/Git checked. The parent reports the child reaped and owned group absent, with zero attempted new CDF calls reported by the child. Original19 mathematical inputs5237853B remain identity-bound; new-task output607610B remained under2MiB. No prompt record or allocation is silently dropped to turn this failure into success.

The inventory also identifies unchanged staged/source-snapshot members already published as Git blobs. Their duplicate bytes are not copied again here. Provider raw observation text preserves u64 fingerprint literals without JavaScript numeric reserialization. No policy training, actor, RNG, seed, mesh or physical-law change is justified by this output-format failure.
