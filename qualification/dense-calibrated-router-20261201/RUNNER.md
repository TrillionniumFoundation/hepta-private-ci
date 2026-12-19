# Development-only continuous calibration runner

This stage implements the separately frozen protocol at commit97b111fb99570a0beacf8af9677d5db491fb956c. It uses the native predict_calibrated command from #7760. Publishing this source does not claim that command or this runner has executed successfully.

The only model inputs are the original completed local1f53 execution and its exact manifest9e7b58fd429c6d929396228bb0be20b8705b40782072bb6906e82c0746e006fe. That execution was fully preserved and independently read back in #7758. The runner verifies every original file against the pinned manifest, verifies original source identity and the old failed-grid outcome, then enumerates the frozen eight groups. The event-sweep function is reused from the already dual-verified diagnostic; each clipped interval's endpoints and midpoint are independently compared against direct row routing before ranking.

The original160 development inputs are the only data passed to native inference. The selected midpoint is confirmed with all four actual native interventions and a label-rotation control. All model artifacts, raw result identities, native operation counters and synchronous child CPU/wall receipts are checked. The script accepts no final-data argument and does not fit a new model.

After native success, SELECTED.json freezes the source, actualELF, protocol, original execution, calibration input, every selected artifact, interval, threshold and native confirmation. All candidate intervals and native outputs remain in the execution directory, including failure receipts. Before any separate final invocation, this complete selection must be published and read back. A missing or failed development selection never opens the final pool.

The next final-only runner is a distinct stage. Nothing in this driver publishes a model, authorizes a payment, or establishes independent development accuracy.

The executable SHA is fixed before calibration and checked immediately before and after every native invocation; SELECTED records that fixed identity. This binds the observed local file bytes and does not authenticate a hostile host's physical execution. Encoder payload byte size, center word bytes, typed native counters and total elapsed nanoseconds are independently checked. The midpoint is derived from the frozen ranking across every distinct row-decision interval, including boundaries where accuracy does not change; no midpoint is hard-coded.

The four model digests and each input digest are also fixed before native invocation. Each call checks those original identities both before and after execution, and its receipt must name those fixed digests. Label controls have their own input commitment. Mutation controls cover replacement before a call and during a controlled hook; they execute no model and are not host attestation.
