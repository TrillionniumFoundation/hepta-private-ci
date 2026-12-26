# Actual executor scope

This is a new native rog standard-library profile, created through the existing authorized hepta-runtime host. It does not allocate cloud resources, probe authentication, import the LP in the parent, or rerun an older experiment.

The caller supplies the actual published full Git commit and the expected executor manifest. The executor verifies its complete source closure, the fixed plan, the exact interpreter and the expected scientific manifest/member hashes before copying an immutable snapshot and launching one child. The publication-to-source association is established by the parent's independent Git readback, not by an unimplemented network check inside this script.

The entry+120-second limit applies to launch admission and waiting. The child has a separate 110-second wait budget and a 100-second cooperative arithmetic deadline; CPU100/105, memory512MiB, file4MiB and descriptor64 limits are set by the child before LP imports. The final deadline test occurs after durable intent/stream opening and immediately before Popen. Two-second TERM/KILL graces, parent filesystem I/O and archive construction are outside a strict real-time total wall bound.

The 16MiB scientific evidence cap, 2MiB logical file cap and 32MiB post-archive transport gate are independent. A lack of storage or an OS write failure remains a failure; all available prefixes and original archives remain in place. An output archive is not slimmed or overwritten to obtain a successful transport status.

No retries occur. Expected input/resource refusals are part of the frozen finite matrix; an unexpected first failure stops the entire qualification. The original stdout/stderr, actual start/termination and source snapshots are retained before any derivative report.

The arithmetic API counts admitted/returned/validated operations. These are not all machine instructions, actual decoder cost, or a proof that a deployed table lookup has the same cost as a neural gate.
