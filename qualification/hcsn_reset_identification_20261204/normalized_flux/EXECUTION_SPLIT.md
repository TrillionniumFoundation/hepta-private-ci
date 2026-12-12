# Execution split before the first kernel result

The first local combined qualification exited at `import torch` before entering
main: the local Python runtime has NumPy/SciPy but no Torch. Its original source,
seal, stdout and traceback are preserved in `local_dependency_failure/`.

Before any kernel construction or output inspection, separate the pure NumPy
builder from the Torch adapter. The adapter class body and every mathematical
formula, quadrature size, input, tolerance and gate remain unchanged. Construction
and independent BVP comparisons can now run in the existing CPU environment.
The exact fixed arrays are sealed before the Torch stage runs in an authorized
environment with an already installed Torch.

The two Torch numerical gates remain required and pending until actually run.
Successful NumPy or BVP output cannot stand in for them. Neither stage requires
a GPU, installation into a shared environment, training or new observations.

The original protocol remains unchanged. This amendment records the execution
dependency repair; it does not retrospectively label the failed import a
successful qualification.
