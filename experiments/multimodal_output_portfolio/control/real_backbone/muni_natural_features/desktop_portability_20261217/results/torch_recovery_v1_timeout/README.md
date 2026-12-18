# Torch recovery v1: actual timeout, preserved original evidence

Original job `1a286569b8f-774e-3715`, request digest `5cb1bdd4bb7ee18ae1af62e620667d5bb67f833e8a84f175dd864059d3ff4107`, terminated with H state `timed_out`, exit 124, at Unix ms 1797551985152. The original launch and terminal status are preserved as exact H observation text; their u64 fingerprint text has not been parsed and reserialized.

The complete original stdout is 3547 bytes (35 progress records); stderr is empty. The stable stopped partial wheel is 140232704 bytes, SHA256 `2721ddf3ca010325779111eaa78c625f05b44a654246a8448a75947d559ba7cd`. The required intact wheel remains 196253677 bytes, SHA256 `5a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f`. This archive records identity metadata; it does not contain the wheel binary.

The program's own final receipt was not acquired. Two failed ordinary receipt reads and the directory observation are retained. They must not be rewritten as a successful self-receipt or as proof of a completed dependency installation. No wheel METADATA admission, pip installation, model import or natural experiment is established by this run.

Source review identified that the direct network loop checks its deadline around a blocking read and lacks an independently supervising parent. A socket can continue receiving within its socket timeout while the absolute phase deadline passes. This is a structural risk inferred from source; the exact interrupted call in this original run was not observed. A separately reviewed parent/worker v2 is prepared to resume the stopped prefix in a new directory with unchanged 1800-second inner/1830-second H budgets. Original failed dependency-plan and recovery-v1 files remain untouched.
