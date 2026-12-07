"""Second-degree positive propagation, with the same paired-rate evaluator."""
from positive_paired import paired_rate_function
from positive_taylor import forward as propagate


def forward(model, params, x):
    run = propagate(model, params, x, full_order=2,
                    rate_function=None if model.arm == "tanh" else paired_rate_function(model))
    run["rate_profile"] = "one_positive_bernoulli_and_nonnegative_sum"
    return run
