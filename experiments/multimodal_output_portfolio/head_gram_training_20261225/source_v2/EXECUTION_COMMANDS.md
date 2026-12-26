# Operator execution interface, not an execution receipt

Use an actual published full COMMIT, the actual new EXECUTOR_MANIFEST_SHA, and the actual publication JSON. The parent owns source publication and launch authorization. Each OUTPUT below is new and is not changed after any result. One CPU, nice15; the caller process timeout and MemoryMax are those declared for the role in PROTOCOL.json. Four thread variables are set to1 by the outer supervisor. Its internal child selects one inherited affinity CPU.

## First pure I/O gate

/usr/bin/python3 -I -S -B SOURCE/execution/execute_once.py --role io --commit COMMIT --executor-manifest EXECUTOR_MANIFEST_SHA --publication ACTUAL_PUBLICATION.json --output IO_OUTPUT

The role accepts no --head-archive, --gram-archive, or prior qualification flags. It has10 fixed cases, a18s child wait,20s launch/wait accounting,10/12s CPU and512MiB AS; caller60s/one CPU. The operator must retain the actual host terminal and full stdout/stderr. These are limits, not a measured result.

## Assembly after actual I/O PASS

/usr/bin/python3 -I -S -B SOURCE/execution/execute_once.py --role assembly --commit COMMIT --executor-manifest EXECUTOR_MANIFEST_SHA --publication ACTUAL_PUBLICATION.json --head-archive ORIGINAL_HEAD_ZIP --gram-archive ORIGINAL_GRAM_ZIP --io-qualification-root IO_OUTPUT/science --io-qualification-manifest IO_FILE_MANIFEST_SHA --output ASSEMBLY_OUTPUT

Use the frozen two original ZIP identities from PROTOCOL.json. IO_FILE_MANIFEST_SHA is computed from the complete actual first I/O outcome, not prefilled. All returned artifacts and actual host exit0 must be read before this separate launch.

## Training after actual assembly PASS

/usr/bin/python3 -I -S -B SOURCE/execution/execute_once.py --role train --commit COMMIT --executor-manifest EXECUTOR_MANIFEST_SHA --publication ACTUAL_PUBLICATION.json --head-archive ORIGINAL_HEAD_ZIP --gram-archive ORIGINAL_GRAM_ZIP --io-qualification-root IO_OUTPUT/science --io-qualification-manifest IO_FILE_MANIFEST_SHA --qualification-root ASSEMBLY_OUTPUT/science --qualification-manifest ASSEMBLY_FILE_MANIFEST_SHA --output TRAIN_OUTPUT

No phase starts merely because an inner JSON says passed. Actual durable terminal/exit, complete manifest and independent parent authorization are required. Assembly/train keep the exact v1 limits and scientific matrix; a failure retains its prefix and stops this version.
