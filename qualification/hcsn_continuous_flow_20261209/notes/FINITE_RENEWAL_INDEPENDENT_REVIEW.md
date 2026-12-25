# 固定半线再生算子的独立数学、历史与实现复核

2026-12-09（America/New_York）。本稿复核 root 的 `finite_renewal` 理论、协议、`renewal.py` 与 `qualify.py`；不修改冻结数值源，也不代替实际资格结果。

## 1. 历史身份与新增范围

已从已观察到的 semigroup 分支 head `23b96089518a3f0ceca5678d86e4944559b07b32` 读取目录，再按返回的 blob SHA 下载源码和测试。完整副本与清单保存于 `history/semigroup_source_23b960/`。每份内容重新计算 Git blob SHA 后与 API 返回值一致。

| 旧文件 | Git blob SHA |
|---|---|
| finite_renewal.py | 0d1021ed1fc2fff9dd23d8ab7f459a29fff77738 |
| tests/test_finite_renewal.py | 51755b97a55a0775640132fe85b45f366ec0f04a |
| tests/test_regenerative.py | 084a445f325e542357229a34f911634abb04aa8b |
| MODEL.md | 0a230449e475781f74c07ac860738e5275ae263d |

另一已观察诊断 head `93c9ab45a7d35cc1a1da74d0b51ca0aed5530c98` 的 MODEL 返回同一个 blob。原 `history/semigroup_20261110/.../MODEL.md` 内容只比该精确源多一个末尾空行，没有数学版本差异。

旧 MODEL 和实际 Torch 实现已经具有 M/J 的有限世代时间域求和、discounted repeated count H、refractory occupancy、有限期 reward value。旧测试已经包含正漂移时的独立第二次首达卷积、occupation 积分、dM/dT=J、M可大于1、perpetual极限、delay onset连续性，以及五个物理参数的 value AD 对有限差分。旧五参数是 log_boundary、mu、sigma、absolute_reset、discount；horizon和refractory明确是固定Python real，拒绝可训练Tensor。

20261208 的 `boundary_transport.py` 还已有有限 count 及 initial/reset 两个 margin 导数。因此不能把新稿记作首次时间域公式、首次有限世代或首次消除固定模型的通用历史卷积。新稿的准确增量是：独立显式 density/count 五方向接口，包含可训练连续 refractory delay；80位精确binary-input导数检查；完整 birth-history delay tangent 与省略项负控；预声明函数scope的计时。新 THEORY/PROTOCOL 首段已据此修正。

## 2. defective 首达律的卷积半群正确

在同一固定边界、常数 μ/σ、每次episode重启使用同一生成元且独立的条件下，正距离首达的缺陷Laplace变换为 `exp(−κ(s)z)`。相乘得到

\[
\widehat h_{x_0}(s)\widehat h_a(s)^n
=\widehat h_{x_0+na}(s).
\]

可将 hitting time 取值域扩为 `[0,∞]`；一旦任何episode永不命中，和为∞。在 μ>0 时，单次命中总质量为 `q_z=exp(−2μz/σ²)<1`，卷积总质量正好是 `q_x q_a^n=q_(x+na)`，无需也不允许重新归一化。强Markov和空间齐次性给出相同结论。

第 n+1 次事件在 nτ 后再加上述active时间，因此固定τ>0下 finite-generation formula 成立。作为额外一致性解释，μ>0时全未来期望事件数为 `q_x/(1−q_a)`，可以大于1，却不是概率；有限时刻 M(t)≤floor(t/τ)+1。μ=0 时有限时间公式仍光滑有效，并不要求有限平均首达时间。

## 3. 五方向梯度与 onset

已逐项独立微分 h 的对数，得到源码中的 h_z、h_μ、h_σ、h_u。对 CDF `Φ(q)+A`，利用 `exp(−2μz/σ²)φ(v)=φ(q)`，得到

\[
F_z=-2\phi(q)/(\sigma\sqrt u)-2\mu A/\sigma^2,
\quad F_\mu=-2zA/\sigma^2,
\]
\[
F_\sigma=2z\phi(q)/(\sigma^2\sqrt u)+4\mu zA/\sigma^3,
\quad F_u=h.
\]

源码中每世代使用 z=x0+na、u=t−nτ，所以 initial/reset/delay 方向分别是 h_z、n h_z、−n h_u；count相应使用 F_z、nF_z、−n h。μ、σ方向直接求和。故 `dM/dτ≤0`，而 `dj/dτ` 可以正负变化，不能把瞬时rate的平移效应误判成count单调性失败。

在严格正initial/reset gap、σ>0、τ>0的局部参数邻域，u↓0时指数 `exp(−z²/(2σ²u))` 压过任意有限次幂。h/F及全部有限阶参数/时间导数的零延拓在onset平坦，因此generation floor变化不会产生额外indicator导数或Dirac项。x0=0的初始命中原子、τ=0的无限世代以及episode内部时变生成元均不在这个结论中。

## 4. causal reference 与独立资格

`causal_reference` 实现 `j=g+K*j` 的整个历史递推；delay tangent包含 `K_τ*j + K*j_τ`。其负控只保留第一项，确实刻意省略了较早birth敏感性。两个端点积分值为零（j(0)=0、延迟后kernel(0)=0），所以当前矩形形式在这两个端点等价于对应trapezoidal端点权重，不存在漏半权重的问题。

精确binary64输入的80位oracle独立写Gaussian reflection并用mpmath.diff求五方向导数；它验证有限求和的数值实现。另一个causal mesh对照验证不同求解表示。后者复用同一first-passage primitive，因此不能单独当成完全独立kernel验证，但与80位oracle组合有明确分工。预设28个时间观察、重复时间、三个mesh、正/零/负漂移均保留，不需要改变门。

该reference不宣称对任意极端参数有全域稳定性；例如无限小delay会带来无法承受的世代数，极小positive elapsed也可能触及有限精度的0×∞表达。当前有限参数集的真实误差门才是数值资格范围。

## 5. 计时与判定的两个保留事项

`qualify.py` 将 `passed` 写入JSON，但没有在false时主动退出非零。root必须读取 `result.json["passed"]`，不能以process rc0代替资格。这不改变既定误差门。

两个被计时完整函数输出scope不同：`evaluate`计算density/count和全部五方向；`causal_reference`计算flow、一个delay tangent及省略项负控。两者固定scope下的真实时间可以报告，但不能称严格同输出工作量的kernel基准，更不能推出BP或全网训练倍速。五次交替顺序是预声明的3AB/2BA，并非完全平衡；全部时点应保留，不取最快值。

复杂度是O(M·G)，G≈T/τ。固定物理T及τ时随采样点数M线性；固定采样间隔而增长物理T时，G同样增长，不能把它描述成任意长上下文下恒定每步成本。此特殊函数不能替代移动双边界、上逃逸、人口反馈或改变reset law的完整状态求解。
