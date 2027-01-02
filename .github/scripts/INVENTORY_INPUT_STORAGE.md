# Restore the explicit consolidation inventory input

The inventory CLI continues to require --inputs and --inputs-sha256. It does
not fetch or restore files automatically. This checkout retains the original
input in the reachable commit 700c47a9d898910bc54467f04b210f3fcd34fc30; the companion
rust_consolidation_inventory.retained.json binds its exact path, mode, Git blob,
length and SHA-256.

Run this from the repository root and choose a new output file:

    python3 -B scripts/restore_retained_file.py \
      --pin .github/scripts/rust_consolidation_inventory.retained.json \
      --output /absolute/new/inventory-input.json.gz

For a shallow checkout, supply --source-repository /absolute/complete/local/repo
with the pinned commit and object. For a source ZIP or a machine without Git,
supply --artifact-file /absolute/original/inventory-input.json.gz instead.
The original file is 428113 bytes with SHA-256 9656675505653a999753927b8ea00722783e8a5b5896bf0dce58b530e338e7d9.
Neither alternative downloads data. An existing damaged checkout file is
refused instead of using a fallback; an existing output is never overwritten.

Then use the restored path in the original inventory invocation:

    --inputs /absolute/new/inventory-input.json.gz
    --inputs-sha256 6e09bbe93f001ad0845287abe0ca616ecb5d44db4e73dbfa4f23acbc669cd873

The loader binds the expanded original JSON (1545528 bytes), whose digest
above is distinct from the compressed-file digest in the retention pin. Its
original compressed and expanded 2 MiB bounds, JSON handling, caller-supplied
arguments, source controls and failure behavior are unchanged. Keep the other
arguments from the original invocation; this storage preparation does not
authorize fetching new branches or executing a catalogue.

The common whole-file restorer admits exactly this one additional pin/input
pair. Its public relative_path function remains restricted to canonical
qualification/ paths, so retained-tree and other consumers gain no new path
permission. This supplement does not change any HIA or protected reference.
