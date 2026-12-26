# Optional visible answer learning in one trusted host

The structural [SDK observation path](../adapter/LIVE.md) never grants
access to text. Keep it unchanged. Implement a separate, disabled-by-default,
in-memory observer for an explicit host-approved plain answer, without
a network listener, transcript scraping, SDK discovery, arbitrary message
stream, credential acquisition, persistent event logging, raw message
storage, model export or any tool action. The trusted host must establish
that the visible output can be used and that the run ended successfully.
No training from private reasoning, tool outputs or assistant arguments.
Use plain strings explicitly supplied by the host. A narrow optional
SDK 0.28.0 final-output adapter must check completion, participant,
terminal item, type and text equality, reject interruption and ambiguous
outputs. Do not expand the privileges of the existing controller.

Separate use for local probability scoring and learning at source scope,
with time limits and explicit per-call opt-in. Derive one five-symbol
count delta for the answer including EOS. Test a global and per-source
model without storing deltas by answer. Object identity for the host
capability is process-local. Require valid grants before invoking a lazy
answer loader. Use an optimistic revision check for commit, with final
grant and expiry checks after projection. A concurrent update, permission
change, cancellation or failed run cannot silently train a stale answer.
A shadow score is computed against the pre-write snapshot, only when
separately permitted. A duplicate opaque event must not update a second
time, even under another identity. Withdrawal invalidates in-flight work,
blocks further learning and removes that source's influence from the
pooled counts. No promise about already returned information, malicious
host code, crash recovery, memory erasure or cross-process rollback.

Prove counter agreement with the [offline byte predictor](../../generation/COLLISIONS.md)
and compare sequential success-only callbacks for the [same public
teacher projections](../../generation/teachers/README.md), using explicit
simulated grants. Compare integer counts after each source and after
withdrawal, coverage, totals, training and independent scoring time,
and measured changes to counts after parallel collisions. Validate
synthetic rejection and cancellation, single-item offline SDK shapes,
and previous structural permissions. Keep no user data or model state
in published output. Do not install a default hook.
