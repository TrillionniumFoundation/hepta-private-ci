# Prospective transfer of the one-pass architecture to a separate audiovisual corpus

Freeze after the 24 one-pass models, the 24 DEMAND models and the 12 high
resolution models, before opening any recordings, loading any new scores
or inspecting transfer performance of the new fits on the old GRID panels.
The public information page and archive sizes are known. No sample,
adaptation, speaker, fee or outcome selection after this point. Keep the
previous nine GRID test people sealed.

**Source.** Najwa Alghamdi, Steve Maddock, Ricard Marxer, Jon Barker and
Guy J. Brown, A corpus of audio-visual Lombard speech with frontal and
profile views, JASA 143, EL523 (2018), [paper](https://doi.org/10.1121/1.5042758),
[release](https://spandh.dcs.shef.ac.uk/avlombard/),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Derived data are prefix summaries and outcome aggregates. No media or
per-person measurements in GitHub. The release describes different
sentence sets and equipment from GRID. No cross-corpus biometric
matching or assertion that the speaker identities are disjoint.

## Split and eligibility

Start with the public release IDs 2 through 55 in numerical order. Group
6 with 29 and 25 with 26, because they repeat sentence lists. A public
split using Python random.Random(71225).sample on these 52 ordered
clusters selects 26 for this trial. The selected IDs are 2, 3, 4, 5, 6, 7,
12, 14, 15, 16, 18, 19, 22, 23, 24, 29, 30, 31, 32, 34, 38, 39, 40, 42, 45,
46 and 49. The remaining 26 clusters are held in reserve for a separate
trial. Only process the selected subset. No replacement. The public
release notes on repeated sentences refer to lists, not proof of
statistical independence.

Pair plain and Lombard speech with frontal and side video by the official
file address. Take an utterance only if both views, speech and the public
six-word GRID code match. Exclude marked mistakes, ambiguous pairings
and incomplete 1.2 s streams. Report every exclusion, missing cluster
or arm. Require all clusters, all four condition-by-view cells per
participant and at least 30 valid utterances per participant per speech
condition. Do not use the filenames as model inputs. The code supplies
the scripted text prompt and goal just as in GRID. Only the first 4,
5, 6, 8 characters are visible by decision time. No voice identification,
condition, camera, speaker, later duration, utterance identifier, future
characters or measurement availability flags passed to the network.

Origin is the start of each released clip. Use full-frame area rescaling
to 32x32 gray at 20 Hz with no view-specific crop or learned timing
offset. Use only frames timestamped before the decision, sampling the last
available frame strictly before each 50 ms boundary. Pair consecutive
samples for absolute motion and use the second for intensity. Resample
audio causally to 16 kHz with fixed delay if necessary. Use the GRID
log RMS convention and equal 25 ms subframes. Apply the same 22-byte
quantization and frozen training cuts. Targets are characters 9 to 16,
frame-24 mean brightness, and 0.8 to 1.2 s mean energy and motion.
Real recorded inputs and numerical prediction targets only. The test does
not assess photorealistic rendering, speech transcription or long videos.

## Primary price and tests

Lock all policies and stored weights by hash, including fallback behavior
and training-only empirical codes. Use the common recursive evaluator
and six announced prices of LATE. For each speaker, camera and condition
compute that stratum's conditional CE for each model. Within a model,
average transformed root values at .45 across the six fees before
inversion. Then take arithmetic means across seeds, the four matched
strata and people in the cluster. Test differences of the resulting
cluster values. No self-calibration on test. Keep counts, prices and
differences by stratum without using them for decisions.

A and B use leak, C and D use the paired first-passage cell. A and C train
with constant risk, B and D with recursive risk. All four restrict the paid
readout to motion and use the training-frozen optional purchase and send
map. Keep all 10 two-sided exact paired sign tests in one Holm family,
ties within 1e-12 excluded. No testing until freeze and validation of
the full panel. Positive differences favor the named first arm.

1. D minus the same D with exchanges disabled and its purchase rules unchanged.
2. D minus the same D with exchanges disabled and its purchase rules reoptimized on training.
3. D minus its frozen static purchase choice with exchanges left on.
4. D minus the unrestricted late readout with matched body and risk.
5. D minus matched balanced DEMAND.
6. D minus matched always-observe MOTION_BITS given the same deployment menu.
7. B minus A.
8. D minus C.
9. D minus B.
10. (D minus C) minus (B minus A).

A candidate for a further controlled trial needs strictly positive means
and Holm p at most .05 in comparisons 1 through 6, no negative mean within
any condition-by-view cell on either exchange contrast, and all code,
profile, input and budget checks. This grants no release permission.
Failure retains the old decision. Do not convert a difference between
separately trained networks into a same-weight timing gain. Track
contract changes and all failed runs. Do not use remaining people for
a repeat of this test. The order of processing within a cluster has no
effect on its weight.
