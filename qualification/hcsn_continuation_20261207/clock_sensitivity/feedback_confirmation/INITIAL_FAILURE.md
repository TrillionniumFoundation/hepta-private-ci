# Known pre-encoder horizon failure and narrow repair

The first source f5176f961895430e8499f55ba607ff4c3aaf0dc8 was run as ROG
job 1a25185edbd-e37d-1913f, in feedback_confirmation_v1. It exited 1 after
.365101796 s. The inherited events() allocates 96 observations at dt=.025,
while the predeclared 2.45-second query requires 98. Independent targets()
therefore raised IndexError on source index 96 during population construction.
The raw seeds were instantiated and independent reference states advanced
partway inside that failed process. These partial reference values were not
inspected. generate() never returned, no backend encoder or prediction ran,
no model loss was observed, and no learned parameter update occurred.
Preserve the original SOURCE, START and logs.

Repair only the input horizon: retain all original 96 event observations
exactly, append two all-zero no-event observations, and give that same extended
timeline to both independent truths and every backend. Seed, query times,
two-world equations, trained parameters, controls and quality/cost gates remain
the original declared choices. The prefix and zero tail are checked at runtime.
This implements an explicit quiet extrapolation interval rather than changing
the query to fit a shorter buffer or removing the extrapolation view.

A new source commit and new feedback_confirmation_v1_retry directory preserve
the failed execution. This is a known pre-encoder implementation failure, not
an unknown cloud request and not a failed scientific result being retried.
Count the failed .365102 s alongside the successful process and report both.
The resulting population is the originally reserved confirmation population;
do not claim a second independently unseen population or omit the first attempt.
