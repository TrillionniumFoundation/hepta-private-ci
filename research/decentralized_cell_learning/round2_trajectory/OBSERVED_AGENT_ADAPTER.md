# Additional visible-tool adapter, declared before teacher data or fitting

The Codex CLI attempts in `EXECUTION_RECOVERY.md` produced zero events. The
remote tunnel remains unavailable. We add an explicit second producer for the
same frozen scientific protocol: a fresh-context collaboration agent observes
only the public synthetic tasks and chooses the tool requests. It is a separate
agent instance in this workspace, not a different provider/model, independent
user, or captured Codex CLI session.

The teacher is instructed not to read oracle tasks, model training/evaluation
files, other agents' work, or existing user sessions. It receives the action
schema and public tasks, writes its selected requests, and invokes
`collect_tool_episode.py`. This collector launches the unchanged `task_tool.py`
subprocess, records bounded stdout/exit/cost and the teacher's exact requests,
and creates a public tool-event projection. Its producer is explicitly
`collaboration-agent-selected-owned-subprocess-v1`. The common event shape is
an adapter wire format, not a claim that Codex emitted it. No reasoning, hidden
prompts or private inference payloads are read, inferred or retained.

The collector marks `turn.completed` only as the end of the tool episode after
a successful child exit; it is not an authenticated model-turn completion. The
independent outcome adapter still checks task/action/input/result and source
bindings before admitting samples. Arbitrary final text is not used for
training. One agent episode is one correlated source, regardless of task count.

Frozen task identities, train/future/retention/next-use split, feature map,
lambda, generations and selection rule remain byte-identical. This amendment
changes only the observational producer and is recorded before any successful
teacher data, fit, holdout score or selection. Both failed CLI attempts remain.
A successful second adapter closes its controlled integration path; the original
CLI transport/startup blocker stays open until that CLI actually executes.
