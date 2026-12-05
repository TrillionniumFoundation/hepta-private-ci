# Exact records in smaller publication files

The original CI run rejected one 688,303-byte JSON record under the existing
512,000-byte limit. A second check interpreted a substring of a base64
transport payload as a spelling error. The original job logs are retained
in publication_history and identified by PACKAGING_V2.json. Neither issue
concerns a rerun or modification of the experiments.

The gradient native result is now stored as a header and separate Adam and
FISTA method records. The readback execution receipt is stored as ordinary
JSON records plus the original binary source archive. The reconstruction
function restores both original files byte for byte and checks their
original SHA256 digests before any verification consumes them. The previous
manifest and verifier are retained as publication history; scientific source,
candidate, plan and outcome bytes are unchanged.

Run `python3 -B reconstruct_artifacts.py` to verify both original records in
memory. Supplying an empty output directory also writes the reconstructed
original paths there, with create-only files. `python3 -B verify_bundle.py`
uses the same reconstruction and runs the unchanged gradient verifier in a
temporary directory. No model forward, fitting or remote read is performed.

The blob-size threshold and spelling configuration have not been relaxed.
