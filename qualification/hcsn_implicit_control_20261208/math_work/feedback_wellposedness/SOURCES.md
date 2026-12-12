# Primary source and proof attribution

The external probabilistic input is:

K. Borovkov and A. Novikov, **Explicit Bounds for Approximation Rates of
Boundary Crossing Probabilities for the Wiener Process**, *Journal of Applied
Probability* 42(1), 82–92 (2005),
[DOI 10.1239/jap/1110381372](https://doi.org/10.1239/jap/1110381372).

The checked full text is the authors' January 2004 Research Paper 115,
hosted by their institutional Quantitative Finance Research Centre:
[UTS author PDF](https://www.uts.edu.au/sites/default/files/qfr-archive-02/QFR-rp115.pdf).
The site may redirect to the equivalent URL
[UTS current path](https://www.uts.edu.au/globalassets/sites/default/files/qfr-archive-02/QFR-rp115.pdf).

Checked on 2026-12-08:

- Theorem 1, PDF page 4, supplies a one-sided Lipschitz-boundary survival
  probability perturbation bound with coefficient \(2.5K+2/\sqrt T\).
- The same theorem supplies the two-sided coefficient \(5K+4/\sqrt T\).
- Lemma 1's proof, PDF pages 10–11, uses a descending tangent-line
  comparison to bound the first-crossing density. The argument is stated
  in the well-posedness proof, with its initial-gap assumption made explicit.

The paper does not analyze the present QVI-derived C/R observations,
refractory feedback network, or its training code. Applying the theorem to
physical-coordinate cohorts, controlling the unbounded Call through a
killed first moment, integrating age observations against the hit CDF,
and constructing the feedback fixed point are separate derivations here.

The QVI and smooth-risk formulas used in those derivations were developed
and independently checked earlier in this workspace:
`../new_free_boundary/`, `../../weight_work/smooth_risk/`, and
`../qvi_temporal_network/THEORY.md`. They are not attributed to the cited
crossing-probability paper or to the original He–Xiong financial model.
