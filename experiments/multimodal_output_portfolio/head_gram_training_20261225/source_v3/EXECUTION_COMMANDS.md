# v3 first attempts after actual publication

The source lives in an independent v3 directory. Parent publication and launch authorization precede every new role. The old v2 I/O result is an explicit immutable prerequisite and is never rerun or relabeled. Its complete science directory and FILE_MANIFEST67c75c6e61c2a3e541f39b0177f0c15fc51f97503fe8d8e0d4e0d0c701bd1cdb are supplied as OLD_IO_ROOT / OLD_IO_MANIFEST. All output directories are create-only.

## Six-case serialization

/usr/bin/python3 -I -S -B SOURCE/execution/execute_once.py --role serialization --commit COMMIT --executor-manifest EXECUTOR_MANIFEST_SHA --publication ACTUAL_PUBLICATION.json --io-qualification-root OLD_IO_ROOT --io-qualification-manifest OLD_IO_MANIFEST --output SERIALIZATION_OUTPUT

Caller60s, oneCPU,512MiB,nice15. Child uses locked Python3.14.4 with NumPy2.3.5 imported only for original Store. No --head-archive, --gram-archive, prior serialization or assembly input is allowed. Six fixed cases;0 QP/model/old scientific input/exp/log; no old ten-case replay.

## Complete new assembly after actual serialization PASS

/usr/bin/python3 -I -S -B SOURCE/execution/execute_once.py --role assembly --commit COMMIT --executor-manifest EXECUTOR_MANIFEST_SHA --publication ACTUAL_PUBLICATION.json --head-archive ORIGINAL_HEAD_ZIP --gram-archive ORIGINAL_GRAM_ZIP --io-qualification-root OLD_IO_ROOT --io-qualification-manifest OLD_IO_MANIFEST --serialization-root SERIALIZATION_OUTPUT/science --serialization-manifest SERIALIZATION_FILE_MANIFEST_SHA --output ASSEMBLY_OUTPUT

Use the original frozen input ZIPs and an actual complete successful serialization manifest. Caller300s/oneCPU/2GiB/nice15; original child caps unchanged. This is a new explicit source revision's84-column gate, not an unknown-effect retry of v2; old static42 work remains charged.

## Training only after actual complete assembly PASS

/usr/bin/python3 -I -S -B SOURCE/execution/execute_once.py --role train --commit COMMIT --executor-manifest EXECUTOR_MANIFEST_SHA --publication ACTUAL_PUBLICATION.json --head-archive ORIGINAL_HEAD_ZIP --gram-archive ORIGINAL_GRAM_ZIP --io-qualification-root OLD_IO_ROOT --io-qualification-manifest OLD_IO_MANIFEST --serialization-root SERIALIZATION_OUTPUT/science --serialization-manifest SERIALIZATION_FILE_MANIFEST_SHA --qualification-root ASSEMBLY_OUTPUT/science --qualification-manifest ASSEMBLY_FILE_MANIFEST_SHA --output TRAIN_OUTPUT

Caller900s/oneCPU/2GiB/nice15. All old training limits and32/96 matrix remain. Real outer exit0, durable complete originals, final close and exact manifests are required; an inner RESULT alone never admits a successor. Unknown durable operations use their original key, never a new output/key retry.
