# CPython and bulk-output preexecution correction

No prepared source, compiler, replay, model or AST was executed for this change.
Old directory carrier15ae45c134d223e8bc58da78aa87a58064bce703 is482 lines and requires Python3.12. ROOT's completed normal private roundtrip reports3.13.18, so that carrier would reject at its version gate before scientific compilation.
New carrier has two closed profiles: local_cpython31216=(3,12,16); colab_cpython31318=(3,13,18). It requires sys.implementation.name=cpython and exact sys.version_info[:3]. Colab entry separately enforces3.13.18.
The two INPUT byte strings are distinct. Only the Colab template's bundle_pin may later be filled; the entry normalizes just that field before hashing the entire template. No arbitrary Python family or installation fallback is allowed.

Static API review:
- Fraction uses integer numerator/denominator arithmetic and canonical numerator/denominator serialization. No floating constructor, formatting-dependent numeric value, new3.14 API, or version-dependent approximate optimizer is used.
- JSON uses explicit separators/sort_keys/allow_nan=false, duplicate-key object_pairs_hook, exact integer/string representations. Bulk streaming iterencode produces the same canonical structure plus one LF.
- Frozen dataclasses are populated by module definitions after the exact ModuleType object is installed in sys.modules. Imported six-module names are unique and registered in explicit dependency order; no old main runs.
- Gzip uses compresslevel=1,mtime=0. The documented3.13 header OS-byte guarantee differs from possible3.12 delegated zlib behavior, so compressed bytes are never asserted identical across runtimes. Every produced gzip has its own full SHA/Git/length, and its one-member bounded CRC-checked decode must equal the complete canonical original.
- Linux resource/signal/affinity APIs remain actual runtime admission obligations. Their failure produces no success; no cgroup/aggregate parent limit is asserted.

Primary documentation read (Python3.13.18 pages):
https://docs.python.org/3.13/library/fractions.html
https://docs.python.org/3.13/library/dataclasses.html
https://docs.python.org/3.13/library/json.html
https://docs.python.org/3.13/library/gzip.html

Output-size review history:
ROOT's first representative-record estimate was6,157,976 B before public-view deduplication. ROOT then read checked_replay_bundle and explicitly withdrew it as a proof of final JSON being over4MiB. No prior execution or output failure is claimed.
V3 nevertheless makes lossless compression an explicit transport/output feature:8 .json.gz files, decoded cap12MiB each, physical4MiB each, joint physical28MiB. It does not split the scientific run, omit records or relax CPU/AS/FSIZE.
The12MiB decoded cap is enforced while encoding and while decoding. It is a finite admission limit, not an asserted maximum for every possible8192-bit record. A real over-cap case remains UNKNOWN_PARTIAL with its saved prefix.
