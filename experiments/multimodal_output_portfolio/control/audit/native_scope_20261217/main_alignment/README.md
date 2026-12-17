# Native gate event-base alignment

The previous head 17216fa2293a520ace0ef2f89602e9a4e42bc636 retained the V8 expectation repair. Its architecture run 50006564667, job 154145420396, rejected the changed base/merge identity before native tests. The original artifact ZIP, identity text, full log and downloaded-byte verification are kept here; that failure is not reclassified as a passing test.

The observed main ref was 215ae819345d0211b512edcbfbe59a03176ee4b8. Its delta from the audited ce719c539b3b2e59be459aae7286c18f57cb0709 consists of six eval files, 752 added lines. The native head's 130 changed paths remained disjoint, and available patches were compared without treating API-omitted patches as empty.

Commit 1d09b070c5e15400890483171d53275154f5d289 has ordered parents [17216fa2293a520ace0ef2f89602e9a4e42bc636, 215ae819345d0211b512edcbfbe59a03176ee4b8] and tree 5de401e26502ed4026d122df5e875df5e82e7523. It preserves the reviewed source and new main delta. Root independently read the immutable commit and audit, then performed a non-forced fast-forward update of the native research branch.

The new PR8583 event binds head 1d09b070 and base 215ae819, with prospective merge 9ffcc70ee2404b81cb0db67c7501fdfcfe231c45. At 09:05:03 UTC, the original new runs were still queued or pending:

| Run | Workflow | Observation |
| --- | --- | --- |
| 50012982639 | blocking | three prerequisite jobs queued |
| 50012982272 | V8 canary | metadata job queued |
| 50012982284 | architecture | pending, no job yet |

Old head 17216's blocking50006564807 and canary50006564889 were actually cancelled. Its architecture source job was cancelled, base-merge job preserved its identity failure, and required aggregate154167125108 remained queued. None of these observations establishes successful execution of the repaired native source.

A PR8570 metadata response briefly showed older base 7c2c37af. An independent direct main-ref read at 08:59:54 UTC still returned 215ae819; that stale PR field was not treated as a new main change and did not cause another merge or rerun.

The architecture workflow also has a prospective race risk: it reads a mutable pull-request merge ref after queueing. Pinning the event merge SHA can preserve validation of the event's exact head/base pair; merge readiness for any later main must remain a separate freshness check. This observation has not changed the workflow or relaunched this event.

Original failed ZIP identity: 371 bytes, SHA256 d70094079d5e6a6db5088c4450321c3efa18ae62d2b542299c2566406ddbde73, artifact17096655825. The outer ZIP is preserved byte-for-byte.

The sibling queue audit records read-only inspection of superseded owned runs. It attempted no cancellation, login, credential-file read or package installation. Queue backlog causation was not established.
