# Checked editing of the native razr GPU model

`checked_head_edit.propose_edit` adds bounded proposal selection around the
existing `provider.protected_head_edit` solver. It directly accepts the native
16,432-byte `HCSNRZR1` envelope: a 64-byte header and 4,092 FP32 coefficients.
The head has 28 rows with 32 stored latent coordinates plus one bias. The
separate 28×71 phone-effect model and the leased NPU stem are different ABIs.

The checked parent used by this qualification is the `hcsn-razr-edit1.weights.bin`
asset extracted from the actual signed 030 APK. Its SHA256 is
`cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced`.
The APK SHA256 is
`ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e`.

## Proposal contract

Call `propose_edit(parent_bytes, supervision, protection, validation,
max_stored_update_norm=...)`. It returns `(selected_bytes, report)` and does not
write a file or interact with a phone. Invalid parent envelopes raise immediately.
Rejection returns the exact original byte object.

Each supervised row supplies an episode ID, a stored FP32 latent key of length
33, an explicit action head (21, 22 or 23), and an authored advisory-score target.
Rows for each action head are solved separately. Unobserved action coordinates
are not converted to negative or zero labels. All protection keys must retain
all 28 original scores within the frozen tolerance. The header, recurrent
weights and every unsupervised head must remain byte-identical.

The existing solver finds an update in the nullspace of the protection keys.
This wrapper rereads the proposed FP32 bytes and bounds the L2 norm of the
actual stored coefficient change. A float64 solution whose FP32 rounding
exceeds that budget is rejected. It then evaluates CPU ABI scores using stored
latent values, ordered bias-first accumulation and a final FP32 score store.
This matches the reference CPU scoring profile; qualification of GPU arithmetic
is a separate device step.

Held-out rows supply frozen expected heads, alternatives, a minimum score above
the unchanged abstain head, a strictly positive ranking margin and any heads
whose scores must be retained. Their episode IDs must be distinct from fitting
and protection episodes. These rows are evaluated only after candidate weights
are fixed. Changing a held-out threshold can veto a proposal but cannot change
its candidate bytes. ID separation is a structural check, not proof that the
caller collected independent real episodes.

## Validation and scope

Run from this directory:

```sh
python3 -B -m unittest -v test_checked_head_edit.py
```

Tests independently construct expected native byte changes, check multiple
action heads, preserve recurrent state and unsupervised outputs, reject an
infeasible protection set, enforce validation ID separation, and reject an
update that crosses the budget only after FP32 storage. The frozen deployed
parent is also exercised. All supervision and held-out keys in these tests are
synthetic. They do not demonstrate successful phone tasks or a trained
foundation model.

The report always leaves `business_adoption_allowed`, `device_validated` and
`real_episode_provenance_verified` false. A successful proposal needs real
model-generated trajectory keys, independently observed app effects, GPU
numerical validation, complete task-cost validation, and the existing
same-owner adoption/rollback protocol before phone deployment. A startup
failure with zero model forwards provides no weight-editing training sample.
