# Actual HCSN module-path amendment

Static source packaging found that three new Python files imported the
`research/cell_federation/hcsn_state_router` documentation directory as if it
contained the executable router/session/native modules. Those modules are
actually at the already frozen paths recorded in SOURCE_BINDINGS.json:

- `tools/hcsn/direct_stem_20261227/hia_renewal/state_router.py`
- `tools/hcsn/direct_stem_20261227/hia_renewal/state_router_session.py`
- `tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py`

Only import statements in records.py, bound_owner.py and bound_step.py change.
The complete router parameters, HCSN equations, budgets and old source bytes
remain unchanged. The Rust executable and its compiled binding also remain
unchanged. Earlier Python checks had parsed syntax only, as their receipts
state; they had not established importability or executed these modules.

The first zero-model process-control source package was prepared but never
executed. Its seven-source manifest omitted the unresolved old modules.
It remains archived under memory-router-process-control-plan-v1; its
SOURCES.json digest is
`5ed399c892fe4b1a9248b46ef8a6471dac0db8037fe0af6d8dad10c986fc8e9f`.
That package and START_COMMAND must not be executed or described as a complete
binding. A new package must resolve all project imports recursively, reject
unresolved project imports, verify each actual file against its frozen Git
blob, and retain the complete source list before the independent execution
review. No Memory, Cell, HIA or process-control execution occurred at discovery.

The zero-model control main also consumes the exact reviewed recursive source
manifest and digest through required command arguments. Its before/after
snapshots cover every member of that manifest, rather than a seven-file
hardcoded list. The five control function bodies and all call limits remain
unchanged. Unresolved project imports now prevent packaging.
