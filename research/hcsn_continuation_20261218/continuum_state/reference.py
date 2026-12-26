"""Independent high-precision state references and finite endpoint transforms."""

import mpmath as mp


def pdf(z):
    return mp.exp(-z*z/2) / mp.sqrt(2*mp.pi)


def cdf(z):
    return mp.erfc(-z/mp.sqrt(2)) / 2


def first_density(distance, time, drift, sigma):
    if time <= 0:
        return mp.mpf(0)
    return distance / (sigma * mp.sqrt(2*mp.pi*time**3)) * mp.exp(
        -(distance + drift*time)**2 / (2*sigma**2*time))


def first_cdf(distance, time, drift, sigma):
    if time <= 0:
        return mp.mpf(0)
    scale = sigma*mp.sqrt(time)
    return (cdf(-(distance + drift*time)/scale)
            + mp.exp(-2*drift*distance/sigma**2) * cdf(-(distance - drift*time)/scale))


def kernel(time, start, position, drift, sigma):
    if time <= 0:
        raise ValueError("ordinary kernel density requires positive time")
    return (mp.exp(-(position-start-drift*time)**2/(2*sigma**2*time))
            * (-mp.expm1(-2*start*position/(sigma**2*time)))
            / (sigma*mp.sqrt(2*mp.pi*time)))


def moments(time, distance, drift, sigma):
    if time == 0:
        return mp.mpf(1), distance, distance**2
    if time < 0:
        raise ValueError("negative kernel time")
    scale = sigma*mp.sqrt(time)

    def positive_part(mean):
        z = mean/scale
        probability = cdf(z)
        normal = pdf(z)
        return (probability, mean*probability + scale*normal,
                (mean**2 + scale**2)*probability + mean*scale*normal)

    positive = positive_part(distance + drift*time)
    negative = positive_part(-distance + drift*time)
    image = mp.exp(-2*drift*distance/sigma**2)
    return tuple(x - image*y for x, y in zip(positive, negative))


def bundle(parameters, digits):
    """Return mp70 convolutions, independent cohort sums and leading constants."""
    with mp.workdps(digits):
        x0, reset, drift, sigma, refractory, horizon = [mp.mpf(str(x)) for x in parameters]
        length = horizon - refractory
        if not length > 0:
            raise ValueError("T > r required")
        depth = int(mp.floor(horizon/refractory))

        def renewal_flux(time, derivative=False):
            result = mp.mpf(0)
            for k in range(depth + 1):
                age = time - k*refractory
                if age <= 0:
                    continue
                distance = x0 + k*reset
                term = first_density(distance, age, drift, sigma)
                if derivative:
                    term *= (-mp.mpf("1.5")/age
                             + distance**2/(2*sigma**2*age**2)
                             - drift**2/(2*sigma**2))
                result += term
            return result

        j_length = renewal_flux(length)
        jp_length = renewal_flux(length, True)
        jp_horizon = renewal_flux(horizon, True)
        points = [mp.mpf(0), mp.sqrt(length)]
        for k in range(1, depth + 1):
            location = length - k*refractory
            if location > 0:
                points.append(mp.sqrt(location))
        points = sorted(set(points))
        initial = moments(horizon, x0, drift, sigma)

        def transformed_density(u):
            if u == 0:
                return 2*j_length/(sigma*mp.sqrt(2*mp.pi))
            age = u*u
            return 2*u*renewal_flux(length-age)*kernel(age, reset, reset, drift, sigma)

        def transformed_moment(u, order):
            if u == 0:
                return mp.mpf(0)
            age = u*u
            return 2*u*renewal_flux(length-age)*moments(age, reset, drift, sigma)[order]

        density_initial = kernel(horizon, x0, reset, drift, sigma)
        convolutions = {
            "active_mass": initial[0] + mp.quad(lambda u: transformed_moment(u, 0), points),
            "reset_density": density_initial + mp.quad(transformed_density, points),
            "second_moment": initial[2] + mp.quad(lambda u: transformed_moment(u, 2), points),
        }
        closed = {"active_mass": initial[0], "reset_density": density_initial,
                  "second_moment": initial[2], "refractory_mass": mp.mpf(0)}
        cohorts = []
        for j in range(1, depth + 1):
            age = horizon-j*refractory
            if age <= 0:
                continue
            distance = x0+(j-1)*reset
            low = moments(age, distance, drift, sigma)
            high = moments(age, distance+reset, drift, sigma)
            row = {"release": j, "age": age, "distance": distance,
                   "low_H0": low[0], "low_H1": low[1], "low_H2": low[2],
                   "high_H0": high[0], "high_H1": high[1], "high_H2": high[2],
                   "active_mass": high[0]-low[0],
                   "reset_density": kernel(age, distance+reset, reset, drift, sigma),
                   "second_moment": high[2]-low[2]-2*reset*low[1]-reset**2*low[0]}
            cohorts.append(row)
            for name in convolutions:
                closed[name] += row[name]
        refractory_terms = []
        for k in range(depth+1):
            distance = x0+k*reset
            upper_time = horizon-k*refractory
            lower_time = horizon-(k+1)*refractory
            upper = first_cdf(distance, upper_time, drift, sigma)
            lower = first_cdf(distance, lower_time, drift, sigma)
            closed["refractory_mass"] += upper-lower
            refractory_terms.append({"index": k, "distance": distance,
                                     "upper_time": upper_time, "lower_time": lower_time,
                                     "upper_cdf": upper, "lower_cdf": lower, "term": upper-lower})
        leading = {
            "active_over_h": -j_length/2,
            "density_over_sqrt_h": mp.zeta(mp.mpf("0.5"))*j_length/(sigma*mp.sqrt(2*mp.pi)),
            "weak_active_over_h2": jp_length/12,
            "weak_second_over_h2": (reset**2*jp_length - (2*drift*reset+sigma**2)*j_length)/12,
            "weak_total_over_h2": jp_horizon/12,
        }

        def serial(value):
            return mp.nstr(value, digits)

        return {
            "precision_digits": digits,
            "parameter_conversion": "decimal string of each frozen JSON scalar",
            "age_sqrt_breakpoints": [serial(x) for x in points],
            "density_transformed_endpoint_u0": serial(transformed_density(mp.mpf(0))),
            "initial_active_density_moment2": [serial(initial[0]), serial(density_initial), serial(initial[2])],
            "convolution": {k: serial(v) for k, v in convolutions.items()},
            "closed": {k: serial(v) for k, v in closed.items()},
            "cohorts": [{k: (v if k == "release" else serial(v)) for k, v in row.items()} for row in cohorts],
            "refractory_terms": [{k: (v if k == "index" else serial(v)) for k, v in row.items()}
                                 for row in refractory_terms],
            "convolution_minus_closed": {k: serial(convolutions[k]-closed[k]) for k in convolutions},
            "mass_balance_minus_one": serial(closed["active_mass"]+closed["refractory_mass"]-1),
            "flux_length": serial(j_length), "flux_derivative_length": serial(jp_length),
            "flux_derivative_horizon": serial(jp_horizon),
            "leading": {k: serial(v) for k, v in leading.items()},
        }


def probes(parameters, ages, digits):
    with mp.workdps(digits):
        _, reset, drift, sigma, _, _ = [mp.mpf(str(x)) for x in parameters]
        values = []
        for age in ages:
            time = mp.mpf(str(float(age)))
            zero, _, second = moments(time, reset, drift, sigma)
            values.append([mp.nstr(zero, digits),
                           mp.nstr(kernel(time, reset, reset, drift, sigma), digits),
                           mp.nstr(second, digits)])
        return values
