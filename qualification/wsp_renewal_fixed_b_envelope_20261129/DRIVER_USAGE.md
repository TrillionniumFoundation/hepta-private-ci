# Actual cached-score envelope execution

This driver reads the existing five Bank83 original-score archives and the existing V3 bound action archives. It checks both against the complete prior result commitments and original source graph identities. It reads the ten original/candidate model files only to check the protected Belief row, other model fields and the exact represented weight ball. It never recomputes a neural score, hidden representation or graph.

The unchanged exact core computes old-policy and V3 values, the independent statewise-Q optimum with the actual terminal ranking fixed, and the unrestricted six-action optimum. It retains every world's exact reward, fee, policy and bound identity plus the selected upper-envelope action arrays, and then summarizes Uall-UB and UB-J(V3). A positive upper gap does not prove any reachable shared-weight improvement.

Run once after source review and the public nine-control CI, with Python3.14.4/NumPy2.3.5 on one CPU/thread and a separately owned private output. The protocol fixes whole-run120CPU, external125/130CPU,180wall seconds and1GiB. Keep raw arrays/graphs/model contents private. Existing fresh confirmation heads and findings are untouched.

CLI: python -B run_actual_envelope.py --inputs INPUTS --pinned PINNED --original-protocol ORIGINAL_PROTOCOL --bank-output BANK_OUTPUT --v3-output V3_OUTPUT --output NEW_PRIVATE_OUTPUT

The driver output includes the full original160-world exact results and complete failure accounting. No additional teaching target, head, optimizer or model call is part of this qualification.
