"""Independent arbitrary-precision reflection and density-convolution checks."""
import mpmath as mp


def cdf(distance, drift, sigma, time):
    if time <= 0:
        return mp.mpf(0)
    root = sigma*mp.sqrt(2*time)
    return (mp.erfc((distance+drift*time)/root)
            +mp.exp(-2*drift*distance/sigma**2)
            *mp.erfc((distance-drift*time)/root))/2


def density(distance, drift, sigma, time):
    if time <= 0:
        return mp.mpf(0)
    return (distance/(sigma*mp.sqrt(2*mp.pi*time**3))
            *mp.exp(-(distance+drift*time)**2/(2*sigma*sigma*time)))


def evaluate(values):
    x, reset, drift, sigma, dead, date, tilt = map(mp.mpf, values)
    count = int(mp.floor(date/dead))+2
    tails = [cdf(x+j*reset, drift, sigma, date-j*dead) for j in range(count)]
    mean = mp.fsum(tails)
    second = mp.fsum((2*j+1)*p for j, p in enumerate(tails))
    tilted_sum = mp.fsum(mp.exp(tilt*j)*p for j, p in enumerate(tails))
    log_mgf = mp.log1p(mp.expm1(tilt)*tilted_sum)
    return (mean, second, log_mgf)


def jacobian(values):
    base = list(map(mp.mpf, values))
    result = []
    for row in range(3):
        derivatives = []
        for col in range(7):
            def function(value):
                args = list(base)
                args[col] = value
                return evaluate(args)[row]
            derivatives.append(mp.diff(function, base[col]))
        result.append(derivatives)
    return result


def second_arrival_convolution(values):
    x, reset, drift, sigma, dead, date = map(mp.mpf, values)
    remaining = date-dead
    integrand = lambda u: density(x, drift, sigma, u)*cdf(reset, drift, sigma, remaining-u)
    return mp.quad(integrand, [0, remaining/4, remaining/2, 3*remaining/4, remaining])
