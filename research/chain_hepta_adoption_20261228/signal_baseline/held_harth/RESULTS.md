# Fixed routing results on three previously observed tasks

Run python3 -ISBO rate.py in this directory. The projection contains class
and subject counts summarized across fixed folds, draw counts, total hits
and six measured scoring durations per path per fold in nanoseconds.
S is the reference. D groups all three paths separately. M pools the two
spectral transforms. Warming, input preparation and fitting are excluded.
The decision rows are identical between D and M on each task.

In the one fixed draw, 19,120 of 23,324 decisions are correct compared with
18,975 for S. All 83 subject and class floors hold, while 18 groups lose
some accuracy. Six scoring permutations were used per fold. All six
task-by-path medians summed over their folds cost more than S yet stay
within the exploratory 20 percent extra cost. That ceiling is insufficient
for parity in correct decisions per second. For identical input counts
and time T, replacing a correct decisions by b needs new time no greater
than T times b/a to preserve that rate. Both dispatches fall short on all
three tasks. Ratios apply within each matched recording only.

For input design, UCI dataset attribution and licensing see the adjacent
DISPATCH.md and PAIR.md. These are aggregate projections from those runs.
They support arithmetic checks without another model run. They do not
establish new-task quality or independent usage.
