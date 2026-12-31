# JD search-home passive-label repair — isolated HOST candidate

This component is based on installed 019's exact combined JAR `1771d5f9fe7c3f283cd60e6f6a65ba602d837919aac095a111fa02ea6cb16d65`. It has not been installed or tested on the phone.

## Observed failure and scope

The retained 019 run successfully closed authentication, retired one unclaimed proposal, and read one fresh home graph. Its search recommendation region changed from one text leaf to two: the primary recommendation and a smaller, non-interactive explanation. The original Node semantic method returned an empty label for two distinct child texts. The original home parser separately required exactly one child. The controller consumer had the same one-child assumption. This caused `HCSN_JD_HOME_NEW_ROUND_CURRENT_HOME_ROLE_REQUIRED`; no search text was submitted.

The candidate accepts a two-leaf layout only when the actual primary region, fixed JD search-bar ancestry, sibling roles, window, bounds, passive text actions, selected home tab, and unique graph paths all meet the explicit checks. The supplementary leaf must be a non-interactive TextView with no description, hint, resource, children, or hidden descendants. The primary label is returned unchanged. The right-hand search button remains a separate role.

Production changes are one owned Java helper and two exact bytecode sites:
- `GeneralAppObservation$Node.semantic`: only the original ambiguous-child empty-label return calls the helper.
- `GeneralAppJdHomeProjection.inspect`: only the one-child predicate gains the validated two-child case.

The original methods, fields, ABI, other instructions, and exception tables are checked by an exact inverse transformation. There is no reconstructed `GeneralAppObservation.java` or `GeneralAppJdHomeProjection.java`. The pre-existing disclosure of 64 inherited classes without original Java source remains applicable. Every other entry of the isolated parent JAR is byte-identical.

The controller adds one data-only helper and one branch to `_home_displayed_text`. The other 50 original functions, apart from that precise inverse-removable branch, retain their original AST. New-round retirement, deduplication, counters, state, model decisions, freshness/currentness and original 16-second windows are unchanged. Serialized evidence never supplies input authority.

## Actual HOST qualification

| Scope | Result |
| --- | --- |
| Actual Node → Menu → Projection → Navigation methods with retained original graph bytes and explicit HOST live-object fixtures | 156 current checks; 19 original-019/legacy controls |
| Exact class inverse, member/ABI and exception-table preservation | 223 assertions, including 6 deliberately damaged-transform controls |
| Consumer with roles exported by the actual candidate JAR | 129 new boundary checks |
| Unchanged inherited typed-round consumer assertions | 235 current checks; 2 frozen-018 controls |

The tests use actual production class methods, but HOST fixtures construct live objects reflectively. They do not run the full Observation constructor, GPU model, capture, full Run, input dispatch or a phone task. The original failed phone result remains failed. Candidate `home_ready` fixtures are explicitly derived HOST fixtures, not rewritten phone receipts.

`qualification-final-runner-r1` reran the same 156/19 tests to validate the combined-JAR entry point on this isolated JAR. It is duplicate coverage and is not added to the counts above.

## Composition

Apply exactly the three class entries in `build-r1/class-overlay.zip`, after checking its parent and entry hashes from `FREEZE-JD-HOME-SUPPLEMENT.json`. Replace the controller consumer with the synchronized source. Do not change any frozen 019 evidence or an installed controller in place.

For the actual final composed JAR, run:

```sh
python3 -I -B qualify_final_jar.py --jar /absolute/final.jar --jar-sha256 ACTUAL_SHA256 --out /absolute/component/qualification-composed-r1
python3 -I -B consumer/qualify_consumer.py --jar /absolute/final.jar --jar-sha256 ACTUAL_SHA256 --out /absolute/component/consumer/qualification-composed-r1
```

The first output directory must be a new direct child of this component directory; the second must be a new direct child of its consumer directory. The component qualifier pins its three owned class bytes and unchanged related JD/Observation/Session/currentness families. It records unrelated composition changes without claiming to qualify them. The compositor must run its own full ABI, class/DEX closure, payload and complete regression gates.

The HOST recipes reference the authorized parent artifact and canonical 013 toolchain by exact hashes. Raw phone graph/owner/workflow files, actual-JAR derived role fixtures, SDK binaries, APK/JAR files, signing material and credentials are excluded from the source publication list. Public source alone does not recreate the missing original classes or provide private phone fixtures.

No new model weights, phone success, purchase, signing, installation, final APK or all-blockers-closed claim is made by this component.
