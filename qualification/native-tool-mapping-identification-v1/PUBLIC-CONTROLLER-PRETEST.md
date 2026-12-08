# Separate fixed-probe controller

Status: PRETEST source only. No controller, native command, tool call or test
was executed. Existing ten producer files and thirteen consumer files are
unchanged. The new controller identity covers the original ten public files
plus four explicitly named controller files in a second public package.

Only complete public Artifact bytes, preceding public probe bodies, public
world/episode identifiers and the already fixed run identifier enter stdin.
No private PLAN, environment commitment, SQLite data, private mapping, raw
tool response, native namespace/custody object or future outcome enters this
copy. The separate owner launcher is not copied to the child.

There are three `next_probe` calls and one `continued_ready` call on the normal
path. The latter checks the complete native-returned continued public state;
it does not perform an update. Every call uses a fresh process and records the
complete stdin, stdout, stderr, launch, return, CPU and wall time, including
failed or timed-out calls. A failed call stops the original task without retry.

The copy/data boundary is not claimed to be an operating-system sandbox.
The code has no dispatch capability and returns no CURRENT token. Before
each future native ACT effect, the still-missing ordinary ACT integration must
check real same-owner current Memory/Artifact, roles/ModelUse and the final
effect boundary. Reusing an earlier CLI receipt cannot meet that requirement.
