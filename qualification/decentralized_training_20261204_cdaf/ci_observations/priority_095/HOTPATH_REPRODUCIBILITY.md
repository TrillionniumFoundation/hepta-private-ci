# Offline verification and explicitly separate optional probes

## Verify the supplement without executing native code

Use Python 3.12+ and the two delivered ZIPs. The verifier reads ZIP members in memory and does not expand the large original history database.

```sh
python3 verify_hotpath_supplement.py --supplement PRIORITY_HOTPATH_SUPPLEMENT.zip --base PRIORITY_READONLY_EVIDENCE.zip
```

It verifies every supplemental manifest entry, the exact base ZIP hash, the full original confirmation report hash, all nine successful and one failed-prefix projections, each pinned Git source blob, and the recorded probe source/binary/raw JSON identities. This is post-result evidence verification, not execution of the original Chain tests.

## Optional read-only reproduction of retained SQLite row observations

The original history artifact is external to this small supplement:

https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47285912190/artifacts/15821016719

Archive SHA256: `29c2e1389ae35d89fcde63cd17bfe3e23861a939485a1eeeef86b8f58fb908cd`.

```sh
python3 read_retained_confirmer.py --archive 15821016719.zip --temporary-parent . > new_sql_readback.json
```

This Linux helper enforces a 10 CPU-second and 768 MiB address-space cap, verifies both archive and exact member hash, expands **one** 172,814,336-byte database temporarily, opens it with `mode=ro&immutable=1` and `query_only`, performs the six documented SELECTs, and removes its own temporary copy. Allow about 180 MiB additional free disk. Compare `results` with `RETAINED_CONFIRMER_SQL.json`; execution timing will differ. It neither interprets unknown journal state as success nor changes database header bytes. No raw database is included in the supplement and no claim of independent native or cryptographic replay is made.

The archived receipt came from the same SELECTs and byte-identical temporary-file procedure executed inline. This relocatable helper adds input SHA checks; it was reviewed but not used to repeat the database reading, because the first successful read was already complete.

## Optional feature probe on a specified Linux host

The included original ELF is platform specific; its exact SHA is in the receipt. Recompiling creates a **new** ELF and does not reproduce the original binary identity.

```sh
cc -O2 -std=c11 -Wall -Wextra -Werror probe_openat2_regular.c -o new_probe_openat2_regular
python3 - <<'PY'
from pathlib import Path
import os
import resource
import subprocess
import tempfile

resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
with tempfile.TemporaryDirectory(prefix='openat2_probe_') as directory:
    parent = Path(directory)
    (parent / 'regular').write_bytes(b'25000 100000\n')
    os.mkfifo(parent / 'fifo')
    (parent / 'symlink').symlink_to('regular')
    result = subprocess.run([str(Path('new_probe_openat2_regular').resolve()), directory],
                            capture_output=True, text=True, timeout=5, check=True)
    print(result.stdout, end='')
PY
```

This probe tests four file kinds once with each of two methods. `fstat` is retained in the new-open method as an independent oracle, so this is not a benchmark or a deployed fast path. It reports the executing host's kernel and architecture. A local result says nothing about a different CI host's ABI support. The preserved run on Linux 6.18.64 rejected the new flag with `EINVAL`; no A/B experiment followed.

Neither optional command is required for the offline package verifier. Neither command launches training, a teacher, a full Chain binary, or a CI matrix.
