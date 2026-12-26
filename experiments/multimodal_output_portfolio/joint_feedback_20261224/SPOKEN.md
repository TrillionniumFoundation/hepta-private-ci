# Unseen structured speech, forecast protocol

New corpus for this experiment. No score on GRID observed when fixing this protocol.
Public [GRID, release 3625687](https://doi.org/10.5281/zenodo.3625687), Cooke,
Barker, Cunningham and Shao, CC BY 4.0. Process only original spoken sentences,
alignment and corresponding videos. Do not redistribute clips, person-level rows or
unmodified transcripts. Do not infer identities, emotions or speaker attributes.
Release checksums, source version, decode failures, coverage and exceptions are part
of the report. There is no speaker 21 video in the release.

* Speakers 1 to 20 are development subjects. Run the primary zero-shot comparison
  there before learning on their data. Speakers 22 through 25 are for tuning.
  Speakers 26 through 34 are withheld for a later frozen comparison. A speaker is
  the unit for the sign test, weight speakers equally and clips equally within.
  Include every usable speech recording. Report missing, malformed and too-short
  clips. No replacement speaker. Keep original speaker numbering only in loaders.
* Start at file origin. Use separated audio at 25 kHz resampled to 16 kHz, 20 fps
  grayscale frames at the same 32 by 32 output as RAVDESS with fixed center crop,
  no adaptive face tracking. Use the original word alignments for text spelling,
  removing nonlexical start/end/silence, mapping digits to their English names,
  separating words by a single space. Keep the existing one-character written
  channel per 100 ms as a separate input, with the original four observation dates
  and targets. This text is explicitly available. Do not call it a transcript
  inferred from the available audio. No synthetic rating labels.
* Before any new training use both existing generators, bounded adaptive holdings,
  all original seeds and every deadline. Compare original, detector mean plus
  English blend, blend alone, detector mean alone and all-last plus blend.
  Primary contrast is detector mean plus blend minus original under bounded
  utility with the centered model. Report the pooled certainty equivalent,
  speaker wins and losses with two-sided exact sign test, log the other arms and
  exponential evaluation as secondary. Separate physical errors and ordered text,
  including the exact eight-character fraction. Replay actual native payments.
* This tests transfer to more word combinations in a constrained grammar.
  It does not establish free speech or long-form decoding. Train and test only
  after the corresponding stages have been frozen. Parsing, spelling conventions
  and file handling can be corrected transparently prior to scoring.
