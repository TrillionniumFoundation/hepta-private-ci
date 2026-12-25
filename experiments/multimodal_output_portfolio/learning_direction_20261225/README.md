# Finite-sample entropic learning directions

This additive research module supplies an interval for a frozen directional
derivative of a terminal entropic objective, then propagates that interval through
a caller-supplied valid curvature and admissibility bound. It addresses the finite
sample ratio-estimation gap identified by the existing actual-output score
interface. It does not replace the general recursive DAG adjoint.

The required conditions are iid evaluation trajectories, a direction selected
independently of them, the actual trajectory law's score, and known population
reward/derivative bounds. Bounds are not learned automatically from sample extrema.
Risk ranges too large for the numeric profile retain a vacuous full interval.
The implementation uses ordinary Python float arithmetic; it is not an
outward-rounded numerical enclosure.

Files:

- `direction_bounds.py`: reusable interval and finite-step bound.
- `verify_direction_bounds.py`: complete Bernoulli sample-count enumeration,
  finite-sample bias checks, positive/negative step-bound checks.
- `THEORY_ZH.md`: assumptions, proofs, source provenance and initial local results.
- `shared_learning_study.py`: six actual shared-parameter training comparisons
  with two binary outputs, exact physical laws, controller work, fixed data and
  validation-selected static schedules.
- `SHARED_STUDY_PROTOCOL_ZH.md`: the protocol frozen before full training,
  including the pre-training correction to charge each controller invocation.
- `plot_shared_learning_study.py`: all six held-out comparisons, preserving
  negative results and individual seeds. Plotting additionally uses Matplotlib.

Run from this directory:

```bash
python3 verify_direction_bounds.py --output /tmp/learning-direction-results.json
```

The output path is explicit so a remote worker can retain its own execution
receipt without overwriting local or historical evidence. This standard-library
workload does not run a media model or assert model quality improvement.

Run the independent finite learning study (requires NumPy):

```bash
python3 shared_learning_study.py --output-dir /tmp/ndu-shared-output
python3 plot_shared_learning_study.py --results /tmp/ndu-shared-output/results.json --output /tmp/ndu-shared-output/comparison.png
```

The learning study enumerates a compatible finite terminal law and uses exact
conditional gradients. It does not claim that the sampled-direction bounds are
already wired into Adam, or that a tanh state is a Hepta/HCSN implementation.
The six runs retain all parameter files, training traces, validation selections,
and every static schedule's held-out metrics. Abstract work units are not
measured FLOPs, hardware latency, or energy.

Reviewed sources:

- Main theory at `c85ff8b89a7111f5deb37e0c42434ab78dac2026`:
  `experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md`
  and `FINITE_HORIZON_SPLIT_ZH.md`.
- Continuation research at `bfffb444e74313430427877dc5c433e64942b266`:
  `research/ndu_continuation_20261223/NDU_GENERATOR_GRADIENT_ZH.md`
  (blob `a5c7ff409758441fc8f27a62b23e647dcfe22974`) and
  `research/ndu_actual_score_gradient_20261223/ACTUAL_SCORE_GRADIENT_ZH.md`
  (blob `120a2ce3678c429fddf1eee6218952902513650e`).

These source documents already establish score/pathwise derivatives, root versus
mean-conditional objectives, stopping semantics, and the biased finite-sample
ratio issue. The present addition is its explicit error and update-bound layer,
not a claim that those preceding formulas are new.

## Actual execution and retained results

- [All six Colab learning results and negative comparisons](SHARED_STUDY_RESULTS_ZH.md).
- [Full original results JSON](results/colab_results.json).
- [Original cloud artifact with frozen sources, logs and six checkpoints](results/original_cloud_bundle.zip).
- [Cloud completion, ownership and release receipt](results/CLOUD_PUBLIC_RECEIPT.json).
- [Native joint adapter validation](../native_joint_20261223/results/mp1_20261225/NATIVE_FINAL_RECEIPT.json).
