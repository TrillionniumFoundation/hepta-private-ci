# Additional overlap sensitivity, after observing the original overlap counts

The original tables report that full visible token histories of some
o4-mini test trials also occur somewhere among support trials. This can
include support events beyond the 32 that are fitted. For the additional
sensitivity, exclude all such test trials by exact complete history,
including that conservative possibility. Do not remove any support task
or refit a model. Recompute Brier and hit at the original path weights
using the remaining events and tasks. Report other cases unchanged.
Keep the complete evaluation as the primary comparison. This exercise
does not account for partial template overlap. A task with no surviving
events contributes no observations to the filtered score.
