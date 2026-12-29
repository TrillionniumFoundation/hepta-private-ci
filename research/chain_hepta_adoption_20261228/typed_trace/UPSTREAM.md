# Unmodified upstream temporal and typed history pass

Snapshot 3d15d49fd56e5d20957f05c3a8882fa4881605c2. This is a research receipt on an independent branch. Its parent does not establish what was compiled. The applied blob set and the resulting hepta-neuron/src tree are in upstream_plan.json. Four changed and six new source files were materialized over the original verified projection in a temporary offline build. The research file named temporal_trace_v2.rs in this directory was deliberately excluded. Do not copy it over upstream's file.

The 344 registered unit keys matched the independent transcript inventory. We actually ran 105 distinct unit keys and observed 105 passes. 95 were existing unit keys, eight covered upstream Temporal V2 and two covered typed history. 239 registered unit tests and all integration tests are outside this particular run. No CI, production activation, cross-operator or model-quality claim follows.

From this directory, verify the retained measurements offline with Python 3 using

```sh
python3 -ISBO upstream389.py --verify native389.json | cmp - native389_output.json
```

The driver checks receipt hashes, the two historical reference runs, listing, command status, selected keys and actual outputs. Rebuilding also requires the authorized private fixture, toolchain and already pinned dependencies. They are outside this research tree.
