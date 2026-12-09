"""Check padding accounting and the shared-prefix first greedy token."""
from pathlib import Path
import json,sys
p,q=map(Path,sys.argv[1:])
rows=[json.loads(v) for v in (p/"observations.jsonl").read_text().splitlines()]
same_top=0;distinct_lengths=0;total=0
for r in rows:
 for states in r["orders"].values():
  for s in states.values():
   total+=1
   t=s["first_unrestricted_top_tokens"]
   same_top+=int(t[0]==t[1])
   distinct_lengths+=int(len({len(x["ids"]) for x in s["teacher_forced_scores"].values()})>1)
assert total==288
(q/"causal_pair_check.json").write_text(json.dumps({"batches":total,"same_first_unrestricted_argmax":same_top,"batches_with_different_suffix_lengths":distinct_lengths,"scope":"First position is the same fully shared prompt before either country suffix. A shared argmax is a numerical sanity check and does not prove equal complete logit vectors."},indent=2)+"\n")
print(total,same_top,distinct_lengths)
