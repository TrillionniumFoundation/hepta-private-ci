# Fixed integer video delivery — SOURCE_ONLY

Install the three full pinned modules in order: `integer_fp32_dyadic_mix`,
`integer_video_transport`, `integer_video_delivery`. The physical owner calls
`run_delivery(private_input_directory, owned_output_path, fresh_work_dict)`
exactly once. The returned object is the same caller-owned dictionary. Both
paths are absolute ASCII strings of at most 256 characters. The output parent
already exists as an owned directory; the output file is create-only.

The bulk source has only been AST parsed. No kernel, bulk function, model,
optimizer, old reducer or qualification menu has been invoked. The original
219-line kernel is byte-identical, with its independent pin. Its fixed26
qualification is a separate task and is not repeated here.

## Frozen inputs and meaning

The transport module pins all ten exported files: 7,962,416 bytes total, each
below 4 MiB, with 426,192 bytes left under the 8 MiB cap. The manifest pins the
nine other files; its own exact bytes are pinned by the module. Source modules
are in the separately capped SOURCE, not additional private inputs.

Four original raw files retain COPY, FINAL100, target and old delivered words.
Old delivered is checked for byte identity only. The unchanged old binding
and complete original continuous ZIP remain inputs. All 19 ZIP members and
the original RESULT identity are checked; the reader's archive/28 member pins
must equal the original binding. The selected weight is read from
`work.optimizer_result.history[best_index=15].weight`, namely
`6396442686814087 / 18014398509481984`. The saved
`selected_ideal_regret_upper` is consumed as an exact decimal rational pair.
Approximate display fields are not used. Beta 1/4, delta 1, and the complete
34-window order must match. No optimizer is called again.

This is a new posthoc delivery on the same observed windows. The original
frozen test policy and result remain unchanged. Physical costs stay `None`;
neither fresh holdout performance nor a model-class optimum is claimed.

## Execution graph and retained values

Each of 417,792 words calls the unchanged pixel kernel once at p/2^54. An
independent integer decoder evaluates COPY, FINAL100, target and returned
output in units 2^-149. Each window retains exact delivered and ideal squared
error sums, common denominators, exact MSEs, signed MSE difference and maximum
pixel rounding error. There are 34 windows of 12,288 RGB values. One new
uniform-34 NDU objective is enclosed with one isqrt call at 64 fractional bits.
The root operands, returned floor and two square comparisons are retained.

The current full pixel journal, last completed pixel, and every window's last
completed pixel are retained. This is not a claim to store 417,792 verbose
operation journals: every completed output word is instead preserved in the
raw output file. Current arithmetic operands, returned values and partial
accumulators remain visible after failure.

`kernel_calls_entered` counts call-site attempts; `kernel_calls_returned`
counts returns. `completed_words` counts words included in both accumulators
and the pending output buffer. These may exceed the physical file prefix.
`sse_terms` and `ideal_sse_terms` distinguish an interrupted accumulation from
a complete word. Actual observed output bytes, complete-word count and trailing
partial-word bytes are separate fields.

Writes are at most 16,384 bytes, complete short writes, and latch the first
sink failure. They are never replayed after failure. The full failed chunk
and pending bytes are retained as bounded hexadecimal strings. Finish tries
fsync, close, independent physical-prefix read/hash and parent-directory
fsync. A failed prefix read remains explicitly partial, never a whole hash.

Both success and failure attempt all ten after-pins. Work first errors survive
close/fsync/readback/after-pin errors. Fraction serialization does not reapply
arithmetic bounds; a rejected returned operand can therefore be retained.

## Physical owner still to freeze

The final owner must verify full SOURCE and per-module pins before import,
bind the interpreter/runtime and a fresh root/key, enforce resource limits,
and retain the work dictionary once even when the call raises. A separate
returned summary contains only counts/identity. It must independently attempt
report and final receipt even after raw-output failure, and check real exit
zero and complete durable artifacts plus both streams. Unknown execution is
not retried. The current packet is function source; no CPU600 bulk request has
been dispatched. The accompanying literal table leaves substantial room for
this owner, but the final assembled SOURCE must itself be measured under
262,144 bytes with every injection and terminal newline included.
