# Fixed S32 proposal trial

This source snapshot precedes the scientific run. It changes proposal learning and
candidate persistence while retaining the four arms, four proposals per arm,
eight training and eight evaluation participants, actual codecs, exact finite law,
NDU gate, and the experiment-specific strict per-modality content gate.

Each proposal takes 32 fixed-mu supervised head steps, followed by the existing
single NDU surrogate step. A rejected candidate continues learning offline; the
selected checkpoint changes only according to the original arm's gate. The direct
supervision, extra compute and persistent candidate are three simultaneous
changes. A comparison with the old single-step experiment does not isolate NDU
benefit or establish training acceleration.

PROTOCOL_ZH.md gives the mathematics, data boundary, exact work counts, limitations
and the predeclared resource limit. task/ contains the exact ten-file runner input
namespace. PROCESS.json is the normal runtime request. The original admission and
lifecycle helpers, input bank, producer identities and runtime lock remain fixed.
The read-only resource check passed before dispatch; it did not run training.

Root review parsed all eight Python source files, recomputed all five worker Git
blob identities and SHA-256 values, compared the parent changes, and checked the
fixed-mu cache against the actual tree. Parent checks independently trace candidate
and selected checkpoint identities, 32-step records, output namespace and added
work counts. This is source and contract review, not numerical execution.

The sole planned run uses the already verified desktop runtime with 600 seconds
wall time, 480/481 seconds CPU limits, one CPU, 1 GiB memory and the unchanged
96 MiB whole-output budget. Cloud resource checks did not yield an executable
Colab/Kaggle route for these fixed private inputs. All completed outputs, holds,
failures and actual cost measurements will be retained. No result is prefilled.
