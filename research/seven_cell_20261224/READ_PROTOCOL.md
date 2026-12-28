# Does the prepared choice pay for a real local read?

Freeze this before acquiring the series. Source is the [UCI Beijing PM2.5 data](https://doi.org/10.24432/C5JS49) by Song Chen (2015). This is a mechanical read experiment on a fixed retrospective partition of a public series. It carries no real-world authority. No user data, external effect, background schedule or change to the default daemon is involved.

## Input and timing

Use the first three calendar years 2010–2012 to estimate a single transition table. Bin the present reading by cuts 25, 50, 75, 100, 150 (equality goes right), plus a separate missing bin. Target a valid reading at least 75 in the next hour. Discard pairs with missing target from the table and require adjacent timestamps both in the training years. Jeffreys smoothing, nearest Q24 with ties to even.

Use 24 blocks, one per month of 2013 and 2014, with ten start times from 08:00 through 17:00 inclusive on the 15th local date in the file. No replacement or retry of a missing month. Each starts a new journal and a new history. Every step writes the current bin's estimate to the real MEM pair. Sparse holds the initial high/low indication mapped to 3/4 or 1/4, with 1/2 if unavailable. The first and latest MEM registers and the held Sparse value are the sole numerical input. Use the nine forecasts and the deployed-in-test discount 15/16, starting with zero losses. A second actual preparation on the identical committed readset always uses the frozen zero state. Score only the live forecaster's issued operation. Keep the comparison separate.

## Effect and outcome

The custodian puts a fixed-size record into one of two local lookup partitions by the target's class. A valid row belongs to exactly one. A missing target has two explicit empty slots. A separate consumer must receive the prepared selection, record the question and persist its initial choice before opening either target entry. Read the selected side first. On a complete empty reply pay for one fallback read of the other side. Never equate a read error or an empty result by itself with a low reading. Verify a returned row, key and partition. Bind feedback to the original question, selected evaluation, query and observed bytes. On no valid answer retain the pending question, stop the block and charge both reads. Do not count an unattempted suffix as successes. Missing source files, bad records, violated budgets or inconsistent bindings fail the run. Reopen between recording and settling. A replay of the same receipt must not change the anchor or charge a new update.

The dataset owner and the test runner are controlled by the same researcher. Process or directory separation does not constitute an independent measurement authority. The signed material in the Agentd fixture is test-only. The worker performs local reads only. The feedback circuit neither authorizes a product action nor updates a production model.

## Decision and costs

Report all 240 opportunities, attempted, unanswered, skipped and verified counts. Count initial hits and actual reads. Reconstruct counterfactual read counts from the two complete partitions. Report misses, total reads per verified outcome including fruitless reads, and mean Brier on verified queries. Compare with the zero-state canonical control, first MEM, latest MEM, current binary persistence (missing gives 1/2), constant half and held Sparse alone. For noncanonical controls use the high side on equality. Report ties and the actual canonical choice. Report training rows, HIA transport, computation, retained bytes and time separately from logical read counts.

The live route must strictly reduce total read count and Brier relative to both the frozen canonical route and latest MEM. Also require at least 216 verified queries, every attempted read accounted for and no process failure. Do not change this rule after scoring. A failure of this criterion does not undo a correct state transition. The 24 months share the fitted table, temporal dependence and the same city. No population superiority or recursive self-improvement follows. Any follow-up changes must be evaluated separately.
