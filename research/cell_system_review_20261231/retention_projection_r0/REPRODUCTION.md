# Reproduce the exact reference contracts

Unzip PUBLIC_INPUTS_AND_RECORDS.zip into a new directory. It contains complete frozen source/input sets and separate historical execution records. Preserve the saved result directories.

The generic source writes R0-named payloads because its runner is unchanged. The retained result under general_execution_r1 is the distinct R1 rerun, never a replacement for the unavailable R0 records.

Run the generic reference in the freshly extracted general_source_r0 directory:

    python3 -I -S -B run_qualification.py --manifest-sha256 205e544eec01907c8ae5653c7a608f3c2d6067475f20d9ac5d9f725d88af0e40

Run the narrow reference in the freshly extracted narrow_source_r0 directory:

    python3 -I -S -B qualify_reference.py --manifest-sha256 e8d53ea4d82eb988c0a120224861d6747f4d7c6f9b89e0337ac4caccbaaab6db

The runners refuse to overwrite prior results. Their source and input hashes are checked before and after execution. These commands execute finite Python integer references and exact Fraction oracles; they do not invoke HIA, machine code, models or an owner. Every new run has its own observed time and execution identity.

The generated .hepta file is an unqualified HIA source candidate. It requires a separate official toolchain and ABI gate. It must not be promoted by treating the reference logs as native execution.
