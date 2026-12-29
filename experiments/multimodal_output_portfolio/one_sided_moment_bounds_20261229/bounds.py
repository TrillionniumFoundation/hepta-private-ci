"""One-sided moment estimates on the full projected rectangle."""
import math

from ..moment_ndu_risk_20261229.moment_risk import Driver, from_moments


def projected_estimate(mean_hat, second_hat, absolute_bound, driver, reward=0.0):
    if (not math.isfinite(absolute_bound) or absolute_bound <= 0
            or not math.isfinite(mean_hat) or not math.isfinite(second_hat)):
        raise ValueError("positive finite range and finite moment estimates required")
    mean = min(0.0,max(-absolute_bound,mean_hat))
    second = min(absolute_bound**2,max(0.0,second_hat))
    variance = max(0.0,second-mean*mean)
    result = from_moments(mean,variance,driver,reward)
    return {**result,"projected_mean":mean,"projected_second":second,
            "variance_was_clipped":second < mean*mean}


def error_bound(driver, absolute_bound, mean_error, second_error, reward_error=0.0, implicit_residual=0.0):
    values = (absolute_bound,mean_error,second_error,reward_error,implicit_residual)
    if any(not math.isfinite(x) or x < 0 for x in values):
        raise ValueError("finite nonnegative range and error bounds required")
    lm = max(1.0,driver.beta*absolute_bound-1.0)
    return driver.inverse_lipschitz*(lm*mean_error+.5*driver.beta*second_error
                                   +driver.dt*reward_error+implicit_residual)


def sample_bounds(absolute_bound,samples,failure_probability,contexts=1):
    if (not math.isfinite(absolute_bound) or absolute_bound <= 0
            or isinstance(samples,bool) or not isinstance(samples,int) or samples < 1
            or isinstance(contexts,bool) or not isinstance(contexts,int) or contexts < 1
            or not 0 < failure_probability < 1):
        raise ValueError("positive range, integer sample/context counts, failure probability in (0,1) required")
    factor = math.sqrt(math.log(4*contexts/failure_probability)/(2*samples))
    return {"mean_error":absolute_bound*factor,"second_error":absolute_bound**2*factor}
