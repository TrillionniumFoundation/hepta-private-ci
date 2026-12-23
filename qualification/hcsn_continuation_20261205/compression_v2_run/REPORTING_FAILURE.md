# Reporting failure and preserved candidate

The single sealed producer exited with code 1 after it had written `producer/arrays.npz`. Its final report attempted `abs(null_residuals)` where the operand is a Python list. The untouched stderr and lifecycle record retain this error.

The saved array contains all 202 eliminations, the unique 55-atom candidate, 6701 floating diagnostic values and derivatives, and all 20 original paired timings for each batch. `recover_producer_report.py` reads those exact bytes, independently replays the logged arithmetic updates without running SVD or selecting a new candidate, and writes `RECOVERED_PRODUCER_REPORT.json`. All recovery checks passed. It is a reconstructed report, not a successful producer exit. Reduction-only time, main-entry time and captured warning records were not saved and cannot be recovered; whole-process time is retained separately.

`report_bug_fix.patch` supplies the minimal future reporting correction. It has not been applied to the sealed source and the producer has not been rerun. The independent interval verifier binds the unique saved candidate by SHA256 and will determine its fixed-kernel approximation result. The original precision and all six gates remain unchanged.
