# Exact NFC admission correction

The actual pinned tokenizer has the normalizer `{"type":"NFC"}`. Its original
`tokenizer.json` is 11,422,654 bytes with SHA-256
`aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4`.
The previous source incorrectly required `normalizer is None`. Actual request
`ndu-constrained96-ec2b-20261219-v1` therefore stopped during tokenizer admission,
before weight loading. Dispatch, synchronized, retained and uncertain call
counts were all zero. Its failure and original sources remain preserved; this
correction does not replace that result with a successful observation.

## Restricted proof domain

[Unicode UAX #15, revision 58, §1.3](https://www.unicode.org/reports/tr15/tr15-58.html#Description_Norm)
specifies that strings containing only U+0000 through U+007F are unchanged by
Unicode normalization. Every accepted output byte is printable ASCII, and
concatenating ASCII byte strings remains ASCII. Hence NFC is the identity on
every complete output and every prefix admitted by this decoder.

This reasoning is restricted to ASCII. [Section 1.4](https://www.unicode.org/reports/tr15/tr15-58.html#Concatenation)
explicitly warns that normalized Unicode strings are not generally closed under
concatenation: separately normalized `a` and U+0302 can compose when joined.
Neither successful singleton checks nor this patch establishes arbitrary Unicode
composition. The ByteLevel byte-alphabet proof and whole-output decoding checks
in `PROOF_ZH.md` remain independently necessary. A normalizer is part of encoding;
it is not an extra decoder transformation used to repair generated output.

## Exact runtime contract

The data-only inspection permits identity (`None`) for existing synthetic
fixtures and the exact JSON object `{"type":"NFC"}`. It rejects other normalizer
types, sequences and extra configuration keys. Actual fixed-file admission
requires exact NFC in both the pinned original and live backend. The normalizer
remains inside the source-bound contract digest checked again on every output.

Before any model call, the actual backend's `normalize_str` must return its input
for the empty string, all 128 ASCII singletons, all 16,384 ordered ASCII pairs and
four bounded ASCII sequences, whose maximum length is 128. The receipt records
these counts under `normalizer_observations`, the exact configuration, the ASCII
domain, and `general_unicode_concatenation_claim: false`. These observations test
the loaded implementation; the Unicode restricted-domain theorem supplies the
unbounded-string reasoning. No identity fallback exists in production admission.

The full pinned-file identities, library versions, sole ByteLevel decoder,
ordinary token exclusions, one-byte coverage, actual singleton/concatenation
decode checks, EOS checks, per-call live binding and complete raw decode equality
remain required. Model weights, input masks, prompts, seeds, sampling parameters,
score retention and action costs do not change.

## Validation status

`NFC_REGRESSION_RECEIPT.json` records six targeted passing tests using synthetic
objects and the local Unicode library. They cover exact NFC table preservation,
changed contract binding, rejection of unsupported definitions, observed ASCII
changes at single/pair/long-string boundaries, and rejection of missing/identity
backends at the production observation boundary. They include the Unicode
concatenation counterexample. Model, GPU and network calls are zero.

The corrected actual pinned tokenizer and actual CPU processor preflight remain
pending at this source freeze. They must run against the retained original
tokenizer files and fixed libraries before another generation request. Successful
synthetic checks are not a replacement for that gate, nor evidence of improved
caption accuracy.
