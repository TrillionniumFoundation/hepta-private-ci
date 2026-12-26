# GRID alignment and reject handling, before any GRID model score

The official WAVs are excerpts. Directly taking time zero of both assets would
misalign them. Keep the original [plan](SPOKEN.md) and use this explicit loader
correction. Coverage was inspected on release metadata. The stored speaker split
always refers to the original video/audio archive indices. A complete key-set
permutation attaches the matching word alignments. Never feed a filename, subject ID,
future word, endpoint or future availability indicator to a policy.

1. Match each set of 1,000 WAV basenames to exactly one complete set of 1,000
   spelling-checked alignment keys. Require a permutation of all 34 groups, prove
   each paired video key is in its own WAV group, report how many directory numbers
   differ. Name strings only identify assets. Written input always comes from the
   aligned six-word string, at the same artificial character pace as before.
2. Use the original recording clock. For each lexical interval [A,B] in 25 kHz ticks
   the released audio has B−A+501 samples. Use the symmetric convention [A−250,B+250]
   inclusive. This is a specified alignment assumption. A separate empirical check
   against embedded compressed audio is diagnostic only. Do not estimate a per-clip
   shift in the controller, and do not use a target to move a window.
3. For each 25 ms feature require real source coverage including past filter taps.
   Use a causal, delayed polyphase FIR from 25 kHz to 16 kHz. Supply zero features
   for unavailable input blocks as a missing-value convention for the frozen model,
   and retain a separate validity vector. Do not impute missing target audio. Exclude
   from the four-head comparison when any of the 16 target blocks is not observed.
   Report those counts. This selects for an early enough speech onset and must be
   included in interpretation. Availability on a visible prefix is assumed provided
   with the sensor, not obtained by transcribing that prefix.
4. A short or broken full MPEG is eligible only with 24 usable 20 fps frames.
   The initial truncated-process check was sensitive to decoder read-ahead status
   on one record. For full rejects, compare two strict decodes through error or EOF.
   Require at least 24 frames on both, identical first 24, and equality with all
   complete prefix outputs from three forced stops. Later exit statuses are counted
   separately. Incomplete files do not supply labels. Retain the exploratory first
   and fourth archive checks. No subject replacement.
5. Retain all seven arms in the native runner for an independent replay of the first
   five comparisons in the plan. The two added descriptive arms are suffix counts and
   last-motion detection. No refitting. The decision and score under the primary
   joint intervention remain unchanged.
