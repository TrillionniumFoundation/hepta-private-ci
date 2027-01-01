# Prospective sensor readout comparison

This protocol is fixed before collecting the first result on this source for this study.
Public data: HARTH, Logacjov et al., UCI Machine Learning Repository, DOI 10.24432/C5NC90,
https://archive.ics.uci.edu/dataset/779/harth (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/).
The code transforms recordings into labeled motion windows and reports aggregate measurements only.

Sort the 22 subject filenames by number, assign zero-based ranks and hold out each parity in turn.
No validation or selection. At offsets 0,500,1000,... take 125 rows with one unchanging
known activity and successive timestamp gaps in (0,40] ms. Use centered back acceleration,
thigh acceleration and back acceleration as nine channels. The population is steady-label
intervals on this grid. Report candidate and retained counts. Keep all eligible windows.
Normalize with fitting people only. Keep twelve output slots in both folds.

Primary contrast N vs S. S uses the existing 144 spectral features and ridge coefficient 0.01;
N uses the frozen 234 features and up to six centers per fitting person and class with the
same two bandwidths and ridge coefficient as in the previous study. L fits a linear ridge
on N's 234 features to isolate feature and kernel changes. Run all three, no subsequent choice.
Primary success requires strictly higher equal-person mean, nondecreasing worst person
and nondecreasing worst pooled class recall. Require 22 persons and 12 classes represented.
Report separately whether any person or class loses more than five percentage points.
Operational criterion: N must take no more total application scoring time than S. Score
after one warm pass on at most 32 rows, three passes per fitted arm in alternating order,
median by fold then sum. Include feature construction, scores and decisions. Exclude data
preparation, normalization, fitting, imports, warmup, I/O and scheduling.
Candidate adoption in this comparison needs all three quality conditions, the five-point
guard and the operational condition. No inference about an independent user or consensus.
No reuse of a test outcome as a training label or as a selector.
