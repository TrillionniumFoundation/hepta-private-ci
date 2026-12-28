# Primary statistical sources

- Wassily Hoeffding (1963), *Probability Inequalities for Sums of Bounded Random Variables*,
  Journal of the American Statistical Association 58(301), 13–30.
  [Publisher DOI](https://doi.org/10.1080/01621459.1963.10500830),
  [original-paper PDF](https://www.cs.rpi.edu/academics/courses/spring06/random/hoefding.pdf).
  Used only for the fixed-sample bounded-mean exponential inequality.
- Pascal Massart (1990), *The Tight Constant in the Dvoretzky–Kiefer–Wolfowitz Inequality*,
  Annals of Probability 18(3), 1269–1283.
  [Publisher DOI](https://doi.org/10.1214/aop/1176990746).
  The implemented confidence construction uses the conservative two-sided
  `2*exp(-2*n*epsilon**2)` CDF bound.
- Henry W. J. Reeve (2024), *A short proof of the Dvoretzky–Kiefer–Wolfowitz–Massart inequality*.
  [Version 1 primary text](https://arxiv.org/html/2403.16651v1),
  [paper record](https://arxiv.org/abs/2403.16651).
  Its assumptions and treatment of one-sided/local refinements were checked.
  Those refinements are not substituted into this frozen experiment.

The quantile-envelope calculation, rectangular optimization, gain minimization,
sample-planning algebra and the `1/81` joint-event example are derived in this
continuation. They are not presented as the cited papers' claims or as new
concentration theorems. No source establishes IID or coverage for the old archive.
