# Agentd context lease final-use validation

The wrapper now revalidates the same owner, process generation, plan and monotonic lease after the final core await. A lease that expires while live authority and durable-store checks suspend cannot escape as an accepted context.

Original source history is retained in history.pack.b64, based on 93508b1a3681c97b6213fd0236f164b428e72e56. Import the decoded pack with git index-pack --strict --stdin after fetching the base. The final source commit is 470de50b3a105db05d2479a75a85c23da7313459; publication reapplies exactly its five changed source blobs onto 7773c4d2094ea73de12116c8238030ceace744cc, whose source preimages match the original base.

The deterministic regression first failed on the unmodified production implementation. The provider expires only the test-private lease during the second live-authority call; the stable positive path and exact final-use conflict are both asserted. No production hook, sleep, longer lease, or relaxed assertion was introduced.

Native macOS ARM64 validation: one targeted test and all 15 context tests passed. The complete Agentd library run on final commit 470de50b3a105db05d2479a75a85c23da7313459 passed all 266 tests, with zero skips, using a short process-local TMPDIR. The first full run of the same source passed 262 and failed four signed-control fixtures before their assertions because the default macOS temporary path exceeded SUN_LEN. Both complete original runs are retained. This is not a Windows result.

Scoped just fix and just fmt completed. The remaining changes from those commands collapse the existing lease registry if, remove two last-use test clones and remove a needless formatted-string borrow; full 266-test validation ran on these final exact source bytes.

complete-evidence.tar.gz.b64 decodes to 73,336 bytes, SHA256 8ea6043919086eda850366b9967de438dd91e7f36aafa8ff45090818bcd67e70. Its 19 original evidence files and their sizes/hashes were independently verified against MANIFEST.json. The history pack is 39,736 bytes, SHA256 9e29b2e44f168746442c4e6c7907730d39032dc5cc789b71decdf6af196956d6.
