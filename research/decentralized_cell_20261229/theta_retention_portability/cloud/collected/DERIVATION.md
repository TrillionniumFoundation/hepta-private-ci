# Materialized retention control repair

## Preserved failure and unchanged contract

Original GitHub run52471737049/job162324806304 at1466940 has theta-memory39/42.
The complete failed artifact is in ../upstream380/ci-observation, SHA-256
ac14e3ae33078417e0ad0b741504972a5fc7280449af1f06d31999246a03fac0.
Its memory.py and qualify.py hashes equal audited main380. The unchanged
contract is norm(K@candidate-K@prior) <= 1e-10*max(1,norm(K@prior)), evaluated
on the actual binary64 candidate. The old decimal-scale controls can produce
zero observed drift with separate rounded multiply/add; zero is not a
violation. The failed assertion therefore does not itself show a faulty gate.

Only qualify.py and a new qualification test file change. memory.py, default
retention/update thresholds, workflow, original RESULTS.local.json and old CI
failure remain intact. Revision5 emits all three old predicate outcomes as
legacy observations and substitutes three proved violations plus three
positive controls:45 checks, not a relabeled old42/42 result.

## Exact binary64 witness

Fix m in {40,48,50}, s=2^m, q=ulp(s)=2^(m-52), u=ulp(3s)=2q. Use
prior=(3s,s), K=(1,-3), X=(1,0), target=X prior+u. The exact constrained
delta=(u,u/3) satisfies K delta=0. Coordinate-wise round-to-nearest/even gives

    C=(3s+u,s+q)=(nextafter(3s,+inf),nextafter(s,+inf)).

The actual materialized coordinates have exact retained drift C0-3C1=-q.
Fraction.from_float represents these coordinates exactly, independently of
BLAS, SVD and the proposal's reported diagnostics. All values are normal,
finite binary64, with no underflow/overflow issue.

Separate multiplication rounds 3C1=3s+3q, a halfway case at spacing2q, to
the even endpoint3s+4q; the sum is -2q=-u. Fusing the second product into
the sum, or using exact accumulation, yields -q=-u/2. Fusing the first
product yields -u because multiplication by1 is exact. Four independently
modeled operation orders therefore give only {-u,-u/2}, both beyond1e-10.
The smallest declared violation is2^-12. The materialized update norm is
sqrt(5)*q, at most0.56, below the unchanged budget10.

The positive control uses delta=(3u,u), whose candidate=(3s+3u,s+u) has
exactly zero retained drift in all four operation orders. Its update norm
is below1.59. The default production API must return this candidate, so an
implementation that refuses everything cannot pass.

## Actual solver and diagnostic separation

The default API call must reject each negative witness with the specific
retention error. A separate pure diagnostic call with retention_tolerance1.0
only exposes the candidate to compare its bits to the independent oracle;
it is explicitly diagnostic_candidate_is_not_admitted. It never supplies the
acceptance decision. The strict negative and positive calls use the unchanged
default1e-10 gate. This diagnostic pattern does not change memory.py or any
production threshold; the existing norm-control also uses a separate relaxed
retention profile to isolate its norm gate.

The scalar reduced solve is well-conditioned. Nevertheless, each actual run
must produce precisely the independently expected candidate coordinates;
failure is recorded. There is no assertion that every possible SVD backend
must be accurate, or that four arithmetic profiles cover arbitrary rounding
modes. The explicit scope is ordinary round-to-nearest/even binary64.

## Regression and evidence scope

Six tests check: the old fixture's zero-drift order; four exact profiles for
every exponent32..51; real API positive/negative behavior; omitted retention
gate; blanket refusal; and substituted diagnostic candidate. The last three
are temporary test-local fault injections, never a production gate change.

The fixed binary scales follow the derivation without a random seed. A
preliminary local probe tested32,40,48,50,51 and all five had the predicted
rejection; three scales with large threshold margin are frozen here.
Local baseline42/42, new45/45 and six tests passed in NumPy2.3.5/SciPy1.17.0;
raw local records are retained under evidence/. Independent-environment
results must bind these exact bytes and retain old/new failures separately.

These are CPU numerical qualifications, not a new selection/holdout study,
large-model training, semantic quality, HIA, model activation or PoUW proof.
