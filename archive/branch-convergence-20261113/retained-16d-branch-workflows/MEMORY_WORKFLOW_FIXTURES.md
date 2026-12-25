# Memory workflow scheduling fixtures

These four original YAML files are retained as byte-exact scheduling fixtures
from commit 16d1daa65192b152b232d3536f0a87d1fea7b11f. The Qwen parity, strict Stem
audit and Strong RAG workflows only named the historical
codex/memory-cell-evidence-20261008 push branch. The separate reviewed-format
job was restricted to pull request 1452. They are not active main workflows.
The Strong RAG file reuses its already retained source blob.

The memory-workflow-fixtures-source-index.json file records each original path,
blob, digest and retained location. The workflow_contract_fixtures.py module in
scripts/memory_cell reads only these four explicitly registered records, checks
their exact bytes, rejects unexpected active copies, and does not provide a
missing-file fallback for live workflows.

The original Strict Source path test uses a temporary physical fixture with the
original YAML and seven files read from the real checkout. Missing, linked or
changed-while-reading inputs fail. Its original path assertions therefore remain
executable without writing the retired workflow back into .github/workflows.
This historical contract result is not a claim that the old branch trigger runs
on main.

The pretrained projection, Smol pilot, source preflight and source-write
workflows retain their complete original push and manual dispatch entrypoints,
pinned corpus/environment, separate formatting checks, full regression commands,
and original final failure gates. Their model runs and remote artifact access
are not executed or certified by these portable scheduling tests.

The two unchanged original workflow-test modules and all assertions in the
three fixture-adapted modules remain present. Full Memory package qualification
is separate from this fixture suite and from the MEM1/MEM3 workflow.
