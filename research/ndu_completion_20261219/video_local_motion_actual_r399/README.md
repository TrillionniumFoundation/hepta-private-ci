# Original video experiment and complete archive

VIDEO_COMPLETE.tar.gz is the original 5,616,691-byte archive, SHA-256 34e80d88ca1f7d5783397d83cf03fd0acd74df9674c8edc4db027a5a8c4586d9. Root read it back from ordinary commit 5a6c75a4dcc3fa0406d033f4d7a9542232fa8cd3 in base64, decoded the complete bytes, and independently matched the length and SHA-256 before the ref update.

The archive contains 28 original science/owner files plus its manifest. The retained join checks all 29 members and gzip CRC, including 15 original text files and 13 saved tensor files. The 86 original transport pages and their complete offsets/digests remain indexed; the local exec transport disconnection at page 66 did not cause a repeated remote read or a scientific replay.

The original 100-step run completed, but validation selected STEP0/COPY. Validation MSE was 0.0003829452809911789 at COPY, 0.0013812366239553493 at STEP50, and 0.0011859358865740157 at STEP100. Selected test MSE was 0.0031474688191347367, equal to COPY. The original learned-path and quality gates were false. Those negative results and the trained STEP100 checkpoint remain intact; later saved-data curve analysis is separately versioned.

The archive join is a saved-data verification, not another model run. The original science H job is rog/1a2d3f752cb-5600-32ee; the separate read-only archive collector is rog/1a2d3ff10a3-5600-3387. No training or test is rerun to produce this publication.
