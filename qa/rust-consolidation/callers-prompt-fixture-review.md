# Prompt fixture source classification

## Scope

Base: `edea616be8443a462ffbb481fef1d8c0052e995b`.

CI job `161469063505` reported
`codex-rs/hepta-agentd/src/intelligence_cell_physical_prompt_fixture.rs`
as an unexpected `final_use_open_state` caller. The helper opens a real
`FinalUseAuthority`, signs fixture grants, admits real prompt factors and
realizations, and prepares actual prompt delivery. Its fixed synthetic signing
key is a test fixture, not a production root of trust.

The existing registration chain is entirely below a test-only root:

| Source | Existing registration | Base blob |
| --- | --- | --- |
| `hepta-agentd/src/intelligence_product.rs` | `#[cfg(test)]` plus `intelligence_product_tests.rs` as `tests` | `c338182e6ee90a482aa97e68628fd6affae163fc` |
| `hepta-agentd/src/intelligence_product_tests.rs` | `intelligence_cell_tests.rs` as `cell` | `269897d3e284bbbdbf8986f3279ea2aca29396ce` |
| `hepta-agentd/src/intelligence_cell_tests.rs` | `intelligence_cell_physical_tests.rs` as `physical` | `6e75958eecba050cc56105f7c4a1a867ffb79d46` |
| `hepta-agentd/src/intelligence_cell_physical_tests.rs` | `intelligence_cell_physical_prompt_fixture.rs` as `prompt` | `1eb36221eb560e77b13f5aebbd7179197febf6d5` |

All paths in the table are relative to `codex-rs/`. Repository-wide exact
module/path searches found no additional registration of this helper.

## Change and permission boundary

Add a leading `#![cfg(test)]` to the fixture file. This makes the helper's existing
test identity explicit to both the compiler and the two source inventories.
The original scanner already handles leading file-level test attributes; no
scanner logic, ignored path rule, authority inventory, or product caller set is
changed. If this file is accidentally registered from a production module in
the future, its synthetic key and authority constructor remain unavailable.

The original fixture body, parent registrations, timeout values, tests and
assertions are unchanged. Removing exactly the added attribute and its following
blank line reconstructs the original file byte for byte.

## Validation

- Original fixture SHA-256:
  `5eef8a602bae5e0a7a547a893f65bf9748c8a0bc19c51899fd0c7861912efea7`.
- Patched fixture SHA-256:
  `17e26c93727a666f2d6577ead860ba204a0ef74a97a8bf7312e2f8d2466e1652`.
- The original `verify_hepta_callers.py` `self-test` entry point passed.
  Missing sparse Python dependencies were read unchanged from their exact Git
  blobs in memory; no scanner was patched or stubbed.
- Applying the original non-code and test-item normalization functions to the
  old file finds `FinalUseAuthority::open_state_dir`. Applying them to the new
  file yields no production code. The four exact registration snippets above
  were asserted against the base commit.
- Rust execution and formatting require the parent-owned native environment;
  `just`, `rustc`, and `cargo` are not installed in this cloud worktree. This
  review does not claim a native Rust test pass or a full repository caller
  proof pass.

This isolated fix closes the false production classification of the prompt
fixture. Other retained unregistered implementations and their caller proof
failures require separate ownership and integration decisions; this change does
not hide, delete, test-gate, or whitelist those implementations.
