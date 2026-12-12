# Checked primary source and theorem scope

Rolando Rebolledo, **Central Limit Theorems for Local Martingales**,
*Zeitschrift für Wahrscheinlichkeitstheorie und verwandte Gebiete* 51,
269–286 (1980), [DOI 10.1007/BF00587353](https://doi.org/10.1007/BF00587353).

The full original article was read from its
[publisher PDF](https://link.springer.com/content/pdf/10.1007/BF00587353.pdf)
on 2026-12-08. Section II, Proposition 1 (printed page 273 / PDF page 5)
is the result used: a uniformly vanishing bound on martingale jumps,
together with predictable quadratic variation converging to a deterministic
continuous increasing function, gives the functional Gaussian-martingale
limit. The predictable bracket, jump bound, and negligible drift correction
for the auxiliary physical chain are derived explicitly in README Sections
3–5.

The article is not cited as a theorem about the present absorbing
finite-volume/reset/age/feedback network. The exit continuity, typed exit,
queue delay, vanishing B3 reset support, finite-excursion composition,
observation convergence, and nonlinear feedback identification are
separate steps supplied in this proof. In particular, stopping the chain
would produce a random limiting bracket; the proof-only post-kill
continuation is what gives the deterministic bracket required by the
chosen proposition.

The continuous model's uniqueness result is proved locally in
`../feedback_wellposedness/README.md` and `FINITE_CORRIDOR.md`, whose own
source record identifies the Borovkov–Novikov Brownian crossing estimate.
No general no-delay Markov-chain approximation slogan is used to replace
the delay and exit arguments.
