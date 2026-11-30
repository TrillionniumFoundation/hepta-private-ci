# Independent review of the runtime-bound qualification

The root reviewer checked the source, execution plan, original neural loader,
retained output, and evidence reader. The evidence reader was then run in a
separate local process using Python and NumPy 2.3.5. It imported no product
implementation and performed no new neural generations. `ROOT_AUDIT.json`
records its successful independent reconstruction of the 37 source files,
76 raw evidence files, original model material, state chain, actual answers,
and augmented least-squares coefficients.

The evidence reader uses Python assertions. The published reader now explicitly
rejects optimized Python before opening evidence, because `python -O` would
otherwise remove those checks. `OPTIMIZED_MODE_CONTROL.json` retains the observed
nonzero exit and absence of a result file. This change is limited to the review
helper; none of the qualified runtime source, raw evidence, model bytes or
execution budget was changed.

The original qualifications and failures remain: two synthetic development
inputs, one successful prediction, one failed prediction, no held-out examples,
no Cell weight training, no speed comparison and no complete native-loader or
driver attestation. The wrapper measured 62.580919 seconds on a shared host;
the separate network and review work is outside that interval.
