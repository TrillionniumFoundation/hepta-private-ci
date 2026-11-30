"""Direct correlation edits from joint channel readings and sampled events."""
import json
import numpy as np
from scipy.optimize import brentq
from bridge import bridge, marginals
from verify import image_oracle, vector_survival


def draw(generator, size):
    left = generator.uniform(.25,.95,size=(size,2))
    right = generator.uniform(.25,.95,size=(size,2))
    # pi/3 permits an independent exact finite signed-image teacher.
    probabilities = np.array([image_oracle(a,b,3) for a,b in zip(left,right)])
    labels = generator.random(size) < probabilities
    return left, right, probabilities, labels


def losses(label, prediction):
    return dict(brier=float(np.mean((label-prediction)**2)),
                nll=float(-np.mean(np.where(label,np.log(prediction),np.log1p(-prediction)))))


def main():
    left, right = [.45,.80], [.70,.55]
    initial = bridge(left,right,0)[0]
    # This independent target is an observed *joint* survival value.
    target = image_oracle(left,right,3)
    root = brentq(lambda rho: bridge(left,right,rho)[0]-target,-.8,.8,xtol=5e-14)
    results = []
    for seed in [9373,5881,20119]:
        rng = np.random.default_rng(seed)
        a,b,_,y = draw(rng,4096)
        x,z,truth,holdout = draw(rng,8192)
        def moment(rho):
            return np.mean(vector_survival(a,b,rho))-np.mean(y)
        rho = brentq(moment,-.85,.70,xtol=1e-8)
        predictions = vector_survival(x,z,rho)
        baseline = np.prod((-np.expm1(-2*x*z)),axis=1)
        results.append(dict(seed=seed,fit=rho,
                            train_mean=float(np.mean(y)),holdout_mean=float(np.mean(holdout)),
                            direct=losses(holdout,predictions),independent=losses(holdout,baseline),
                            oracle=losses(holdout,truth),
                            direct_probability_mae=float(np.mean(abs(predictions-truth)))))
    print(json.dumps(dict(analytic_edit=dict(target=target,initial=initial,
                                             recovered=root,abs_error=abs(root+.5),
                                             slope=bridge(left,right,root)[1][-1]),
                          label_fits=results),indent=2))


if __name__ == "__main__":
    main()
