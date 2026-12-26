# Exact overhead reduction for the same witnessed journeys

Replay the six [historical filters](../direct_flight_hint/PLAN.md),
gate and original one-record arm on all 34 already inspected public
deployments. Recompute from the same paid responses and require every
old deterministic result byte for both programs. No new purchases,
extra disclosure, future queries or resampling. Charge the same prices,
grant rules and 0/8/32 overheads. No 511-byte reserve.

The old frame uses 11 bytes for one partial record, including three
for the count. Preserve all support, complete fare, reply and multiple
record semantics, with exactly the same 16-bit fields. Compare these
unicast layouts for a single half when no reply accompanies it.

* Nine bytes. Marker 238 then the raw eight-byte half for any valid
  record, omitting the count. Marker 237 continues to signal the
  original long form. No change to full prices.
* Six bytes if both prices are exact integer multiples of the party
  size, both per-person prices are below a fixed bound, and time is
  an exact multiple of 60 seconds. Use all 16 first bytes 239 through
  254, fixed public roster of endpoints and exclusion of both directed
  endpoints as intermediate stops. Prove the maximal uniform bound.
  Fall back to nine bytes on any miss. Never round a fare or a time.

Emit both candidate encodings and fully decode each before admitting
the old functional path. Check malformed cases, support preservation,
end of date, price extensions, whole seconds outside the minute grid,
corrections and cooperative bid batches. Keep sizes by method and
direction and paired differences against unaltered complete-only
communication. Expose where no compression at all of the partial
payload can recover a gain at the same byte price. No new process
network or payment is being measured.
