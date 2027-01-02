# Integer Bellman bulk source candidate v1

This is an **uncompiled source candidate**, not a qualified native kernel.
It preserves the original foreign-buffer ABI and adds guarded bulk paths to
three internal helpers. The fixed Hepta source installation remains
`4959d90065628ef211531e7272e74d4f980d11b3`.

Candidate source SHA256:
`9ab814164f9dd60b3ca60fd955a2dc97bde4657e8e28ec5547118bfac68e9444`.

The original sibling source must still have SHA256
`50ed655ca6abc5a821bc1ac5014cb98d654600b37f5d007f66d156e384e24390`.
Every analysis script rejects a different original. No script imports Hepta,
invokes a compiler, executes CoreVM, calls native code, or changes the old R2.

## Reproduce source-only checks

From the repository root, these commands print the source calculations without
overwriting the checked-in reports:

```sh
python3 -B tools/hcsn/integer_mass_bellman_bulk_20261231/static_candidate_bounds.py
python3 -B tools/hcsn/integer_mass_bellman_bulk_20261231/static_address_guards.py
```

Both accept `--out PATH` to retain a new create-only JSON report. The address
report includes every one of the 347 distinct argument rows covering all 72
original optimized-helper call sites. Memory values remain unknown during this
abstract address calculation.

To regenerate the exact candidate into a new directory:

```sh
python3 -B tools/hcsn/integer_mass_bellman_bulk_20261231/build_candidate.py --out-dir /tmp/hepta-bulk-source-rebuild-v1
```

The output directory and files belong only to this source build. Existing files
are not overwritten. Compare the generated candidate and patch hashes with
`SOURCE_ONLY_MANIFEST.json` and `CANDIDATE_MANIFEST.json`.

## Bound and scope

The actual candidate instruction count gives a conditional bound of
**7,540,370 VM ticks** for the frozen ordinary head
`b=1/2, p=3/4, cost=1/64, hazard=0, discount=1, H=3, masses=(1,1)`.
The accompanying proof uses every intermediate value, not only the final
answer, to establish four active 32-bit limbs for this head.

The full declared-limb bound is **201,933,698**, still above the service's fixed
10,000,000-step reference budget. The finite-head result does not qualify that
larger input domain, another model, a live owner, or an Agentd task.

`SOURCE_TICK_CERTIFICATE.json` is a source calculation with explicit loop
invariants. It is not a signed HIA verification receipt. The normal/trap byte
equivalence excludes equality of resource-budget interruption prefixes; faster
code intentionally reaches a different point under the same step cap. Host
memory or time failures likewise remain real outcomes to be measured.

The detailed Chinese review is
`research/cell_system_review_20261231/finite_native_bridge/BULK_KERNEL_SOURCE_REVIEW_ZH.md`.

Next executable gate is a separately frozen **compile-only** request to the
unchanged installation, followed by review of the new ELF identity before any
new reference/native qualification. The old ELF and failed R2 identity cannot
be reused as this candidate's success evidence.
