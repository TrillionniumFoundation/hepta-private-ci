# First use with a fixed consumer and indexed signal windows

Use the two previously recorded models with exactly the same local C++ radix
consumer, held person groups and approved decision hashes. This is a delivery
study only. Hold out the first window separately, then score consecutive groups
of 128 through the entire fold. Do not pass labels to the consumer. Verify
the byte length and SHA-256 of each fixed group against its fold manifest.
Repeat the same schedule in two modes with the order balanced between folds.

1. Select normalized-input source channels from the approved local archive.
   This prepares raw float32 windows once, before measuring either mode.
2. Measure the creation and fsync of the input pack and its index separately.
   Include that cost explicitly in any first-install accounting.
3. With the index and model already present, compare full archive read and
   packed read under the same scoring schedule. Time through first decision,
   first batch containing a correct decision and final full result independently.
   Report four matched trials per mode and fold, including initial trials.
   The archive control reopens the original stored array. The pack opens only
   the current group. Never search the labels to decide group size or stop.
4. Require all normalized input bytes, all score bytes, full prediction digest,
   per-class hits and first successful position to equal the corresponding
   full-fold consumer. Include pack creation in the observed cost comparison.
   No inference on physical cold caches, unrelated workloads or production use.

Input transformations from UCI DSADS (Barshan and Altun, DOI
10.24432/C5C59F), https://creativecommons.org/licenses/by/4.0/.
All windows remain in the isolated local evaluation directory.
