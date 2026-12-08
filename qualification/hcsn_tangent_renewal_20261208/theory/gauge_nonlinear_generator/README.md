# 可解非线性漂移：同一生成元的价值、风险、人口解与梯度

本目录把一个明确的非线性扩散族接入已有的有界、反射、reset、正传输时延
人口模型。它保留原来的线性奖励 `g(y)=y-c`，同时得到初等价值/风险算子、
真实首达均值与稳态发放率；通过可逆 gauge 变换，把全人口存在性和有限时
Fréchet 可微性扩展到这个实际非线性生成元。

这是一个受限模型构造。Doob/gauge 变换、双曲漂移和正时延方法均有先例；
本目录不将它们声称为首创，也不声称已经训练出优于已有 encoder 的网络。

## 主要结果

设 `Hα(y)=cosh(sqrt(α)*(L-y))`；负 α 使用 `cos(sqrt(-α)*(L-y))`，
零点使用共同整函数极限。实际漂移是 `μ=2D H'/H`。在整个 `[ell,L]` 上 H
严格为正，且 `|2Dα|<r` 时，有 `r+Dα>0`、`μ'<r` 和 `Lμ μ=0`。

- `THEORY.md` G6–G16 给出同一生成元的初等 `U,C,h,N`，证明 value matching、
  smooth fit、`U'>0`、`K_b<0` 和 `dU/dK=-N`，并完整核对有不应期的任意
  admissible intervention policy 的 QVI 验证。编译的 `K` 必须为正；本组
  固定 `c=2>L=1` 足以保证全部 admissible b 的正成本。
- G17–G20 给出实际 MFPT、stationary density 和 `Φ=1/(d+T)`。这些属于真正
  的扩散/reset 系统，与价值算子使用同一漂移。
- G21–G28 写出完整 forward gauge 和带 H 比值的 physical-flux Volterra 核。
  严格正传输时延与严格正不应期允许固定步长 method of steps，给出有限时间
  内唯一、非负、连续通量的人口解。
- G29–G35 在明确的兼容初态 chart 上扩展连续 Fréchet 定理，包含每个人口
  **一个整段 rollout 中不随时间变动**的 α 参数。输出范数是 `q,b: C1`、
  `J: C`、physical density: `C_t L1`，包含 α=0 的真正导数、初始半迹的抵消
  和完整 reset/history/controller 链。
- G36–G42 独立推导同一非线性生成元的真实瞬态响应 `χ_α(s)`。移动边界通量
  中额外的 `μ(b)J/D` shape 项不可省略；`χ_α(0)=Φ_α'(b)`。严格旧谱余量、
  参数连续性和统一高频尾界证明：在某个尚未量化的 `|α|<ε` 邻域中，三稳态
  分支持续存在，两个外支继续排除右半平面特征根，中支仍有正实根。这是同一个
  非线性族内的存在性结论，不是 α=±0.05 的数值谱证书。

## 一次预注册小核验的完整结果

参数在运行前固定为 `D=1,r=.3,c=2,ell=-2,L=1,a=.9,d=1.755,b=-.7`，
`α∈{-.05,0,.05}`。PROTOCOL 的 SHA256 为
`f12025a71d896f2660da4a73722ce829d89b1c4bdc3a89ae1d889b8614340599`。
全部三个 α、三个差分 ε 和三个空间网格均保留在 `RESULTS.json`。

| α | 编译成本 K | 实际 MFPT T(a;b) | 实际 rate Φ | 独立 U/BVP 最大误差 | N=128 直接 FP 相对 density L1 误差 | N=128 相对 flux 误差 |
|---:|---:|---:|---:|---:|---:|---:|
| −0.05 | 2.7918653019 | 1.5138728562 | 0.3059158444 | 1.543e−12 | 2.1952e−6 | 1.1125e−5 |
| 0 | 2.8216325964 | 1.4400000000 | 0.3129890454 | 6.768e−13 | 2.1429e−6 | 1.0407e−5 |
| 0.05 | 2.8503976154 | 1.3742006501 | 0.3195704309 | 3.062e−12 | 2.4809e−6 | 9.8057e−6 |

独立 BVP 直接使用物理漂移求解，未用解析 `U/h` 初始化。h 的最大误差为
`4.28e-12`，MFPT 最大误差 `1.93e-12`；方程与边界残差最大 `1.12e-15`，
stationary active+refractory 总质量误差最大 `2.23e-16`。α=0 与已冻结的旧
解析实现最大差 `3.22e-15`。

对 `U,C,h,N,K,T,Φ` 的 α 导数，`ε=1e-4,3e-5,1e-5` 全部保存；全部参数、
通道和 ε 中最大的 `|FD-derivative|/(1+|derivative|)` 为 `9.33e-9`。这个
有限差分检查只验证已实现的解析求值程序；连续闭环 Fréchet 定理依靠文档中的
证明，不依靠差分结果推断。

动态核验是**固定吸收边界、零 reinjection 源的线性块**。初始密度为正 gauge
乘上 killed heat 的首个模态；其精确衰减解与精确通量均已知。将精确通量代入
physical Volterra 方程，最大残差 `2.58e-16`。独立的物理 Fokker–Planck
离散直接使用漂移的 Scharfetter–Gummel flux 和吸收/反射条件，演化过程中不
使用 gauge 变换。`N=32,64,128` 的 density 和 flux 误差在每个 α 都下降。

首组科学计算 16 个预设 gate 全部通过，记录 CPU `0.8268 s`、wall `0.8329 s`。
这不是速度对比、训练收益或完整 nonlinear-feedback rollout 的数值验证。

### 首次运行退出码与身份保留

首运行已完整保存 `RESULTS.json` 后，打印 stdout 摘要时，未转换的 `numpy.bool_`
使 `json.dumps` 报错，因此进程退出码为 1。科学 JSON 已成功保存并通过完整
解析。修复仅为 stdout 字典应用已有的 `convert` 函数，没有重新运行科学网格，
没有修改参数、gate 或原结果。

- 首次 verifier 原件在 `initial_source/verify_gauge.py`，SHA
  `7e6f677dee134238057e55a485aedd56e7f3faf1ad1f2cdf7f99fff4fe26ddad`。
- 原始科学结果 SHA
  `38b5ade6e123b81a298f2ba728c6547c3eb6b3ef6e2b483dd161d2685f52268e`。
- `RESULTS.json.source_sha256.verify_gauge.py` 指向该归档原件；当前 verifier
  的科学计算逐句不变，仅最后的 stdout 序列化不同。经过另存路径可重放。
- 事件与修复范围保存在 `RUN_NOTE.json`，不隐藏首次退出码。

## 实现接口与复现

`gauge_channels.py` 提供 scalar α、scalar b 与任意形状 physical y 的初等
求值原型：

- `Parameters`、`gauge`：实际漂移、空间和 α 导数及 H 权重。
- `evaluate`：`U,C,h,N,K,T,Φ`，固定 physical y 的 `db/dalpha`，以及 `dy/dyy`。
- `evaluate_ale`：添加 `db_ale=db+(1-x)dy`，对固定 cell reference x 的边界移动
  求总导数。
- `compile_boundary` 与 `solve_boundary_for_cost`：直接编译目标 b 的正成本和
  单调反解；提供固定成本时的 `db/dalpha=-Kalpha/Kb`。
- `stationary_density`、`physical_kernel_factor`：同一生成元的人口对象与新
  Volterra prefactor 的导数。

采用 scalar 原型是明确范围；本目录没有把新 α 漂移悄悄接进旧的 μ=0 音频
算子，也没有声称提供训练 D/r/d/δ/几何的梯度。由 cell masses 聚合 analytic
channels 时无需额外乘 Δx；仍需把 mass、ALE b 和 α 三条导数全部传回实际
人口算子。先前冻结的 μ=0 solver 不能仅替换读出就变成此新 generator。

从本目录运行：

```bash
python verify_gauge.py --output /tmp/hcsn_gauge_reproduction.json
```

脚本拒绝覆盖已存在的结果文件。`/tmp` 仅为用户可替换的复现输出占位路径，
不是研究输入、私有运营位置或保存结果的必要条件。

## 不能由本结果推出的结论

固定 b 时的 U 是精确价值；b(t) 变化时，C/h/N 只是 frozen-parameter readouts，
不等于动态策略的非平稳未来价值。Call/Put 通道也不是可分别改系数而继续保留
同一价值公式的机械力。学到 α 会改变实际漂移，人口方程和梯度必须同步改变。

完整人口仍保留 active law 和不应期/history，解析稳态 rate 不构成有限状态
闭包。正传输时延定理不能改成零时延；有限时连续可微不能消除 steady fold 的
梯度发散。Section 8 的外支结论仅为特征谱排除；没有证明任意初态收敛、稳定
极限环或无条件优化优势。三个实际核验 α 点的旧谱证书迁移仍未量化。

这里闭合的是“同一可解非线性生成元能否同时接入静态解析算子、真实人口率、
正 delay 全局流和有限时梯度”的受限数学问题。没有新增真实数据训练、test
读取、Transformer/SNN 优越性实验或未经注册的谱网格。
