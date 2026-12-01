"""Population (no data noise) limits of the direct estimator by censoring law."""
from math import exp,log,pi,sqrt
from pathlib import Path
import json
from scipy.integrate import quad


def population(distance,speed,rate,kind):
    def censor_survival(t):
        if kind == "exponential":
            return exp(-rate*t)
        if kind == "erlang2":
            return exp(-2*rate*t)*(1+2*rate*t)
        if kind == "uniform":
            return max(0.,1-rate*t/2)
        raise ValueError(kind)
    upper = 2/rate if kind == "uniform" else float("inf")
    def integral(exponent):
        def density(t):
            return distance/sqrt(2*pi)*t**(exponent-1.5)*exp(-(distance-speed*t)**2/(2*t))*censor_survival(t)
        return quad(density,0,upper,epsabs=1e-12,epsrel=1e-12)[0]
    prob=integral(0)
    avg=integral(1)/prob
    reciprocal=integral(-1)/prob
    fitted_distance=1/sqrt(reciprocal-1/avg)
    fitted_speed=fitted_distance/avg+log(prob)/fitted_distance
    return dict(distance=distance,speed=speed,mean_censor=1/rate,censoring=kind,event_probability=prob,
                limiting_distance=fitted_distance,limiting_speed=fitted_speed,
                distance_relative_bias=fitted_distance/distance-1,speed_relative_bias=fitted_speed/speed-1)


if __name__ == "__main__":
    rows=[population(u,v,.6,kind) for u,v in [(0.8,0.6),(1.,1.),(1.4,0.4)]
          for kind in ["exponential","erlang2","uniform"]]
    assert max(max(abs(r["distance_relative_bias"]),abs(r["speed_relative_bias"])) for r in rows
               if r["censoring"]=="exponential") < 1e-11
    Path(__file__).with_name("censor_sensitivity.json").write_text(json.dumps(rows,indent=2)+"\n")
    print([(r["censoring"],round(r["distance_relative_bias"],4),round(r["speed_relative_bias"],4)) for r in rows])
