"""First-order half predictor with cubic full propagation; coupled order two."""
from positive_paired import paired_rate_function
from positive_taylor import forward as propagate


def forward(model, params, x):
    return propagate(model, params, x, full_order=3, half_order=1,
        rate_function=None if model.arm == "tanh" else paired_rate_function(model))


def native_forward(model, params, x):
    from native_clock import kernel
    return propagate(model, params, x, full_order=3, half_order=1,
        rate_function=None if model.arm == "tanh" else paired_rate_function(model),
        active_propagator=kernel().polynomial)
