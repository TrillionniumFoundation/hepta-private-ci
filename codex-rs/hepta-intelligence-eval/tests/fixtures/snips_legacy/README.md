# Actual pre-fix owner fixtures

These binary files are literal copies of a real original-version capture over
authored two-row numeric test data. The original public E2/E3/E4 owners, real
temporary Files, original Ed25519 test signers and independent in-process Test
Witness produced them. No new implementation manufactured or re-sealed them.

The original production source is commit
`7f85d4db706cef34d1b00333f0c87a29950dca44`; only capture tests were added.

Root ran `capture_actual_legacy_snips_owner_history` successfully on 2026-11-29;
its log SHA256 is `33869b1af58c68a97ef2a424d364fceb53f19e26be06fafe3c459a254343ae1d`.
The immutable full 45-file capture archive SHA256 is
`e56b818ae7bf14658626498b921d8c0136729f263307a8bfd541a5a488590e48`.

The complete old result contains the actual old SNIPS error, zero for constant
reward one half. The no-result case retained inputs and recorded the original
EmptyDataset failure. E2 result sidecars are intentionally omitted here: E2
itself never provided full-result historical readback.

Witness binary snapshots are test fixtures, never production authority. Their
formats and complete fields are decoded by `product_runner_snips_legacy_fixture.rs`.
