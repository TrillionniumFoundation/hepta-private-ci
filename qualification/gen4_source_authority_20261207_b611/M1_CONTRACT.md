# Stage10 M1: inherited metadata plus current fresh Replay

Before implementation/first execution, freeze this bounded contract against Stage9 delivery 4a960166a2db059433eb60dc6aae7bcdfac9ff40 (codex-rs tree 2594fa38a5625e9fe744d445882c08b92435a6f9).

M1 adds only a Memory primitive that holds all original metadata writers and one fresh Replay writer in the same canonical (agent,path) order, sharing one source-count/content/time budget. It returns actual private metadata entries plus actual fresh Replay evidence and preserves every independent postcheck and any entered callback result. Original Replay expiry remains historical metadata; no new grant, Prepare, ParentUse, ModelUpdate, Evaluation or model authority is issued.

The existing single-origin mixed pair remains unchanged. New production code is a separate module plus explicit exports. Inputs require 1..16 inherited domains, at most sixteen total source grants including nonempty fresh Replay, distinct canonical regular single-link SQLite databases, exact source owner/consumer/purpose and the existing 16MiB/30-second maxima.

Meaningful native controls: three genuine DB positive read; separate A/B/C policy revocation; actual wall-clock expiry of two old Replay grants while new Replay stays current; combined three-source budget; duplicate/alias DB and wrong purpose/consumer; opposite input orders with true concurrent writer requests; expired deadline retains the entered result and every metadata/Replay/release postcheck. Any failed compile or assertion remains in the ledger.

Run through just test --locked --offline -p codex-hepta-memory with a specific source-origin test filter. Source freezes and logs precede any fix/fmt. Required just fix and just fmt happen only after all intended tests; no test rerun afterward. M1 has zero model fits and publications and does not close gen4. H1-H4 need their own frozen source/gates and actual original owner/journal integration.
