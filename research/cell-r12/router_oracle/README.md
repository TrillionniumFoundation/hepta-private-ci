# Router reference correction evidence

The manifest is the unchanged evidence receipt from the isolated main-based repair.
The source candidate commit is local; the equivalent published correction is
[5bf480abce5358bc80bdc88c1d827450b9218cda](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5bf480abce5358bc80bdc88c1d827450b9218cda).
The two corrected files have the same SHA-256 values as the receipt.

Retained here: red stderr as deterministic gzip, green stderr and exit codes, formatting stdout and exit, and the original manifest.
The decompressed red stderr retains its original exact bytes and SHA-256, including unittest trailing spaces.
The original source copies and empty output logs are not duplicated; their hashes remain in the receipt.
Original code is retrievable from main e76b324a, and corrected code/tests from the published commit.
The checks cover the Python numerical oracle and adapter, not a full Rust build or production deployment.
