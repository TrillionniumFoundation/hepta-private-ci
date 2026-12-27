# Additional baseline comparisons fixed before scoring

Also score local training only, with and without subsequent local
updates, plus the previous ring-prior and dense-prior local arms
with and without such updates. Training keys may be retained by
their owner only. Compute the hindsight minimum over these six
offline comparator losses separately per panel and receiver.
No comparator uses ongoing exchange. A second hindsight floor
takes the better of the two fully isolated training arms per
receiver. Preserve initialization costs separately. The declared
prefix guarantee is only relative to dense initialization with
strictly local subsequent updates. No hindsight schedule can be
used to set the allowance.