# R16: residual-certified decisions for the R15 fixed-feature ridge replay

## 中文结论：当前冻结面板的证书缺口已收敛，当前证书实现没有速度优势

原始八个组合均完整执行；每个组合包含15,607次加入前预测和15,607次撤回后预测。`binary64_exact`四个批量全部通过；`q24_exact`最初分别有8、15、7、6次拒绝，共36次。原始拒绝、逐行索引、候选输出和完整计时均保留，没有用后续结果覆盖。

随后按单独记录的事后协议，只对这36次拒绝构造查询方向的dual残差证书。36次原拒绝全部重现，36次全部得到更紧的整数证书，量化权重的拟议动作均未改变。这提高的是**原固定面板的证书覆盖**，没有增加训练样本、任务成功、泛化能力或模型能力证据。该事后面板总CPU10.248秒，其中dual认证0.148秒；输入加载与最终写文件不计入该计时，分项只有CPU、wall只记录总体。详见[事后诊断与执行偏差](POSTHOC.md)。

| 批量 | 算术配置 | 原始认证次数 | 原始拒绝次数 | 全流程CPU秒 | 相对本机浮点重新求解 |
|---:|---|---:|---:|---:|---:|
| 1 | binary64_exact | 31,214 | 0 | 203.374 | 68.97× |
| 1 | q24_exact | 31,206 | 8 | 109.745 | 37.22× |
| 8 | binary64_exact | 31,214 | 0 | 48.879 | 74.48× |
| 8 | q24_exact | 31,199 | 15 | 32.505 | 49.53× |
| 64 | binary64_exact | 31,214 | 0 | 12.731 | 74.55× |
| 64 | q24_exact | 31,207 | 7 | 3.345 | 19.58× |
| 256 | binary64_exact | 31,214 | 0 | 4.869 | 165.08× |
| 256 | q24_exact | 31,208 | 6 | 1.916 | 64.95× |

这些不是249,712个独立新任务，而是同一已暴露历史输入在八种配置中的决策检查。上表包含精确统计、权重转换、证书和真实回退成本。相对本机重跑的浮点求解，原始证书程序的CPU为浮点重新求解的19.58–165.08倍；相对完整BP训练的速度仍须另行测量。只有一次计时重复，比例是本机描述性结果。

本轮给出可证明的接受规则，并消除了这份冻结面板剩余的数值认证缺口；不宣称任意未来输入都能被认证，也未打通研究27动作头与原生CellHeadV1 16动作上限的配置差异。原生算术、授权快照、真实用户在线训练、细胞互补性、独立任务收益与链上有用工作仍有各自的证据要求。

This experiment replaces an arbitrary floating score-gap test with a sufficient
mathematical certificate for the **exact intended ridge system**. A successful
certificate proves its selected action equals exact ridge's first-index argmax.
An unsuccessful certificate produces an explicit abstention unless a separately
certified fallback succeeds. This is a numerical reference implementation, not a
production learning, authorization, deployment, useful-work or settlement path.

The inherited R15 experiment used an absolute `1e-8` gap trigger for Cholesky
fallback. That repaired its recorded examples but did not establish a general
rounding bound. In particular, full withdrawal could leave tiny recurrence
weights whose argmax differed from the all-zero ridge solution. R16 addresses
that acceptance condition without treating a floating solve as a proof oracle.

## Scope and pinned lineage

- Upstream R15 commit: `791783001fdc277486e13fbbafed48560306b1fc`.
- Baseline: `qualification/decentralized-cell-learning-r15-20261213/recursive/replay.py`.
- Baseline SHA256: `2495548fe70a6cc28c7754b9ee94f9d252e18ad247867f861862f636d374d36b`.
- Input: `qualification/decentralized-cell-learning-r13-20261212/wsp/cases.npz`.
- Input SHA256: `118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9`.
- Same 15,607 exposed historical rows, 87 accounts, 61 binary features plus bias,
  27 labels, ridge 16, addition order and account-withdrawal seed 8315.
- Same batch widths 1, 8, 64 and 256. Predictions precede additions and follow
  removals. The original stream, recurrence and three floating baseline programs
  are loaded from hash-verified R15 function definitions, without rewriting them.

`PROTOCOL.md` was recorded before numerical runs. Existing R15 observations were
known development evidence; this is not an independent generalization panel.
No extra teacher requests, user trajectories, training objectives or reward
outcomes are introduced.

## Certificate and proof

For the live binary rows, define the exact integer moments

\[
G=\lambda I+X^\top X,\quad T=X^\top Y,\quad W_*=G^{-1}T,\quad\lambda>0.
\]

The row registry checks distinct identifiers and permits removal only of live
samples. Each change updates integer moments after promoting input to `int64`.
Thus the lower bound \(G\succeq\lambda I\) applies to the actual intended matrix,
not to an unbounded perturbation of a floating Gram matrix. Maximum dimensions,
row counts and integer ridge are bounded so these sufficient statistics cannot
overflow `int64`. At every account boundary the replay independently rebuilds
both matrices from retained rows and checks exact equality.

Represent the candidate by exact integers \(Q/D\), with \(D>0\), and compute

\[
R=GQ-DT.
\]

For candidate winner \(a\), competitor \(b\), and query \(x\), let

\[
m=x^\top(Q_a-Q_b),\qquad r=R_a-R_b.
\]

Because \(Q-DW_*=G^{-1}R\),

\[
D\,x^\top(W_{*,a}-W_{*,b})=m-x^\top G^{-1}r,
\qquad |x^\top G^{-1}r|\leq\frac{\|x\|_2\|r\|_2}{\lambda}.
\]

The strictly positive ordering is therefore proved when

\[
m>0\quad\text{and}\quad
m^2\lambda^2>(x^\top x)\sum_i r_i^2.
\]

These are integer comparisons. There is no square-root rounding, tolerance or
unqualified NumPy argmax in acceptance. Equality of both candidate score and
zero error bound proves an exact tie; the smaller index wins. This includes the
all-zero query. If `T` is exactly zero, positive ridge directly gives `W*=0` and
winner 0. That is an explicit exact-solution branch, not a claim that an old
candidate's scores agree after withdrawal.

The bound is sufficient and can be conservative. Even a Cholesky candidate may
fail on a true tie with non-dyadic weights. Such cases remain `action=None` and
are serialized as `-1`, never silently promoted to a successful certificate.

## Two distinct arithmetic profiles

`binary64_exact` transcribes each finite binary64 coefficient through its exact
integer ratio. One common power-of-two denominator gives integer `Q`; candidate
scores are exact sums of the represented dyadic values. The guarantee concerns
these exact scores and the ideal ridge solution. It does **not** promise that a
BLAS accumulation or its argmax will choose the same index near a tie.

`q24_exact` rounds each exact binary64 ratio to the nearest multiple of
\(2^{-24}\), with halfway cases away from zero. It recomputes `GQ-DT` for the
quantized candidate against the **same ideal ridge system**. It does not redefine
the target as a quantized optimum or reuse the pre-quantization residual.
For a coefficient the rounding error is at most \(2^{-25}\); the score error
relative to the unquantized candidate is at most
\(\|x\|_1 2^{-25}\). The certificate itself uses the actual quantized residual,
which includes that error instead of assuming this upper bound is negligible.

The Q24 reference caps coefficient magnitude at 8 and input width at 128. Its
postscaled integer score is bounded by \(2^{34}\). If binary inputs are encoded
as 0 or \(2^{24}\), an affine numerator accumulated before the final division is
bounded by \(2^{58}\), so a signed 64-bit accumulator suffices. Each product is
exactly divisible by \(2^{24}\), giving no truncation error in this binary-input
reference. No 32-bit output saturation or general nonbinary feature arithmetic
is certified here. Native CellHeadV1 integration still requires validation of
its actual arithmetic and schema; this 27-output study exceeds its 16-output
profile. No native, HIA or chain execution is implied.

## Exact implementation and validation

`residual_guard.py` stores validated live rows and exact moments, transcribes
weights, constructs residual witnesses and makes the integer decision. Its
matrix products split large integer coefficients into signed-magnitude limbs.
For every native `int64` multiplication, the absolute-sum bound stays below
\(2^{63}-1\); limbs accumulate as Python arbitrary-precision integers. Residual
squares and final comparisons also use arbitrary-precision integers. This avoids
allocating a `Fraction` for every feature of every replay query.

A frozen witness owns private, read-only coefficient and residual arrays. Public
array properties return diagnostic copies. Its cached norms cannot be corrupted
by changing those returned arrays. A witness remains a certificate of its
snapshot version; the caller must compare its version to the intended state.
It does not authenticate a source, grant permission or establish global freshness.

`test_residual_guard.py` independently constructs Fraction Gaussian-elimination
oracles for 100 small systems, full/partial/complete withdrawal, both numerical
profiles and perturbed candidates. It checks 14,400 candidate decisions: 12,372
accepted and 2,028 refused, with zero false certificates in those probes. Tests
also cover counts exceeding the uint8 range, Q24 half cases, maximum/subnormal
dyadics, nonfinite rejection, strict-bound equality and exact products with up
to 2,100-bit coefficients. `test_state_contract.py` checks atomic failure of
invalid updates and witness immutability after cache population. Tests support
the implementation; the mathematical argument above supplies the stated bound.

## Measurement and interpretation

The measured program includes exact row accounting, recurrence updates, weight
conversion, exact residual construction, exact decisions and actual fallback.
A fallback first solves the exact integer moments in floating arithmetic, then
builds another independent residual certificate. Output counts distinguish a
candidate certificate, the exact zero-RHS solution, a fallback certificate and
remaining abstention. Phase timings, total CPU, wall time, certificate costs and
all abstention row identifiers are retained in `results/results.json`.

Each width uses one timing pass. CPU ratios are descriptive measurements on this
host, not a statistical performance claim. Both certification and correctness
have costs; a slow result must not be presented as a training-time advantage.
Independent boundary reconstruction and diagnostic comparisons with the
floating resolve baseline occur outside the measured program. Capturing the
boundary snapshots themselves is included in cost. Floating resolve is a useful
comparison, not a ground-truth oracle for exact ties.

## Reproduction

From the repository root, with Python, NumPy and SciPy available:

```sh
python3 qualification/decentralized-cell-learning-r16-20261213/residual/test_residual_guard.py
python3 -m unittest discover -s qualification/decentralized-cell-learning-r16-20261213/residual -p test_state_contract.py -v
python3 qualification/decentralized-cell-learning-r16-20261213/residual/replay.py \
  --data qualification/decentralized-cell-learning-r13-20261212/wsp/cases.npz \
  --baseline qualification/decentralized-cell-learning-r15-20261213/recursive/replay.py \
  --output /tmp/hepta-r16-residual-replay --progress
```

Both input and inherited source must match their pinned hashes. NumPy prediction
artifacts contain no new inputs: `predictions` is certified action or -1;
`proposals` is the original candidate's exact-score action; `statuses` uses 0 for
abstention, 1 for candidate certificate, 2 for zero RHS and 3 for certified
fallback. Floating baseline arrays are separately named.

## Remaining boundary

This reference settles a conditional numerical action-acceptance rule. It does
not prove every candidate can be certified efficiently, every exact tie can be
resolved, or a native Q24 implementation is equivalent. It does not establish
that fixed-feature ridge replaces representation learning or BP, that a cell
provides task-level improvement, or that adding users automatically improves a
foundation model. Authorized data acquisition, independent task evaluation,
capability composition, native adoption and real useful-work verification remain
separate requirements from the prior R15 obligation registry.
