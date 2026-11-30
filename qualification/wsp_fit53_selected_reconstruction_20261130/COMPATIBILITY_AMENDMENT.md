# Pre-input failure and original dependency closure amendment

The first original attempt of frozen1586acd4 exited1 during import, before any
input object read, strict score, teacher DP, solver or compression. Python3.14
no longer supplied the private _compression module imported by the unmodified
Python3.12 gzip source. The original failed request, whole archive, full costs
and complete cleanup remain recorded; it is not replayed or relabelled.

This independent revision adds the full unmodified upstream v3.12.14
Lib/_compression.py, alongside the already unchanged gzip.py. The actual
run.load_original_writer helper authenticates both source files, rejects
preloaded modules before executing either file and verifies their actual import
origins. All mathematical code, input objects, numerical profile, limits, alpha,
HEAD and MODEL hard hashes remain unchanged. No header patch or BLAS change.

One new Python3.14.4 interface control calls this same actual entry helper. It
checks refusal of a fabricated foreign dependency, then imports the two real
original modules and compresses one public constant payload once. It imports
no NumPy and repeats none of the three already-passed numerical controls.
This is an import/writer contract control; it is not a ROG runtime observation
or evidence that the old candidate will be recovered.

After this control and independent static review, a new metadata freeze and a
new single owned identity are required. The parent has explicitly authorized
this one compatibility repair attempt following the zero-science refusal.
