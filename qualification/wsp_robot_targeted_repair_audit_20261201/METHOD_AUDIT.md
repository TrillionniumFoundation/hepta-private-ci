# Robot foundation-model targeted repair: source audit

Status: SOURCE_ONLY. No simulator, model, control or provider execution was performed for this audit.

## Finding

This is evidence for failure-conditioned local repair, not a general preservation or global-value guarantee. It offers Hepta a representation-design idea, but no ready-to-replay authored edit or stronger Q/NDU certificate was identified.

## Primary evidence and version

The official record identifies v1 (24 November 2026) as *Sparks of Weight-Space Programming for Robot Foundation Models*, and v2 (25 November 2026, 23:52:43 UTC) as *Weight-Space Programming for Targeted Repair of Robot Foundation Models*, by Kyle Coelho and Eugen Solowjow. The canonical eight-page PDF is currently readable. Version-specific PDF/HTML retrieval failed; third-party mirrors were not used as factual authority. [1–3]

The authors diagnose recurring pi0.5 failures from simulator measurements and activations, then rewrite two near-silent action-expert units. The reported edits affect about 6,000 parameters. Development, validation and locked paired evaluation are separate. Three of five attempted task repairs improved; hammer, bell and basket also incurred 13, 1 and 37 regressions respectively. The work reports no new demonstrations or gradient training during editing, but uses simulator feedback and iterative edits. [2]

The authors' Siemens account adds that the hammer correction improved after four iterations and about 100 simulation runs. Random and reversed corrections use smaller evaluation sets. It expressly limits the result to simulation and does not establish reliability on physical robots. Thus “no new training” does not mean no feedback data, no search or equal total compute to training. An end-to-end editor/query/compute ledger was not identified in the inspected sources. [4]

## Preservation and reproducibility boundary

Near silence on sampled tasks is not global inactivity. Leaving most weights unchanged cannot ensure unchanged actions or occupancy; the reported regressions already rule out universal outcome preservation. The paper and available official article text did not expose an author edit-script, exact delta/checkpoint bundle or runnable release link. Targeted searches found citations and unrelated repositories, not a verified author release. This is a limited source-availability finding, not proof that no repository exists anywhere. The base pi0.5/RoboTwin resources are distinct from the authors' modifications. No reproduction claim is made.

## Hepta increment: our inference

A useful structural abstraction is a conditional residual

\(f_{new}(x)=f_{old}(x)+v\,\phi(w^\top h(x))\).

This equation is our interpretation, not an extracted author algorithm. A localized failure detector plus a specified correction can be a meaningful new family when a fixed readout cannot express the needed predicate. Under Hepta's fixed H49 contract, however, Q147 edits remain linear in the retained features; a new nonlinear detector cannot be assumed to appear through those edits. Reprogramming a hidden unit changes the representation and needs a new model/schema/source family and fresh preservation evidence.

The paper does not provide true reward/transition error bounds for the robust DAG guard, nor a common-action coupling proof, nor an oracle for physical NDU. Our existing exact finite-DAG policy/value gates therefore remain necessary. Its immediate contribution is a testable design hypothesis about selective activation and corrective direction, not grounds to repeat the completed 32-world edit or to claim a new safe global optimizer. No additional experiment is launched by this note.

## Primary references

1. [Official current arXiv record](https://arxiv.org/abs/2611.31715).
2. [Official canonical PDF](https://arxiv.org/pdf/2611.31715), method pp. 1–3, results p. 4, limitations and references pp. 5–6.
3. [Official v1 record](https://arxiv.org/abs/2611.31715v1).
4. [Author Siemens article](https://blog.siemens.com/2026/11/rewriting-a-robots-brain-instead-of-retraining-it/), official indexed text retrieved; direct HTML required JavaScript.

Access date: 2026-12-01 UTC. Existing Hepta actual results and all unknown provider identities are unchanged.
