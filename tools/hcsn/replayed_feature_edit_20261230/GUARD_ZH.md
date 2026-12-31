# 新核心补偿后的轨迹外漂移准入

原候选不能按本轮 `0.001` 数值漂移预算整体验收。原 102 行 holdout 的最大漂移仍是 **0.05762412121937036**，`editor.py`、原 `qualify.py` 和 `QUALIFICATION.json` 均未修改。新增 guard 的作用是明确拒绝条件及逐事件回退，不是把这个坏结果改称成功。

本轮预算用于后续准入分析；不把它写成原实验预注册的标准。原 holdout 已成为已知失败诊断集，没有进入拟合，也不是新的盲测集。

## 1. 三种不同的保证

| 层次 | 新增实现 | 已有保证 | 尚未覆盖 |
|---|---|---|---|
| 解析模型 | `drift_guard.py` | 共同输入历史、给定状态/输入域的实数动力学漂移上界 | 整条浮点执行误差 |
| 当前数值输出 | `paired_guard.py` | 双前向后，按实际 binary64 输出做精确有理数比较；超预算回退 | 独立反事实历史、语义质量、外部动作安全 |
| 部署所有权 | 未接入现有 owner | 本轮没有模型激活、状态迁移或外部动作 | lease/事务/持久化及动作授权集成 |

代码直接使用固定源 `hepta-private-ci@6d341283fb8c4eda5b147f77b4c8fb09c7e305ef` 的 `leased_stem_20261230/model.py`；依赖 blob 与 SHA256 见 `SOURCE_DEPENDENCIES.json`。下面是对该具体核的推导，不能原样推广到任意 HCSN、神经算子或模态编码器。

## 2. 读出误差的两个来源

共同完整历史记为 $H$，旧、新特征为 $f(H),f'(H)$，存储后的读出为 $W,W'$。恒等式为

\[
y'-y=W'(f'-f)+(W'-W)f.
\]

若逐特征的有效界为 $|f'-f|\le d$、$|f|\le F$、$|f'|\le F'$，则第 $j$ 个输出满足

\[
|y'_j-y_j|\le B_j:=\min\left\{
\sum_k|W'_{jk}|d_k+\sum_k|\Delta W_{jk}|F_k,
\sum_k|W_{jk}|d_k+\sum_k|\Delta W_{jk}|F'_k\right\}.
\]

因此单看 `||Delta W||`、保护行残差或特征误差都不足以准入；读出放大必须同时计算。`max_j B_j <= budget` 是充分条件。充分界不通过并不单独证明实际失败；本例另有 0.057624 的真实失败证据。

实现用 `Fraction(float(value))` 精确表示实际存储参数，以有理数计算绝对值、行和、差值和界；平方根采用向上的整数界。用于判定的是有理数，显示的 float 向上取整。这个措施只消除了**上界计算本身**的舍入失真，不会自动证明神经核的浮点执行误差。

## 3. 当前核的有限事件传播界

### 3.1 不变域与门函数

记 boundary 为 $b$，ready 为 $a$，每次事件冻结输入门 $c,p,h\in[0,1]$。当前三角流为

\[
\dot a=\tfrac12-(\tfrac12+h)a,\qquad
\dot b=\tfrac34\left[\tfrac{3c+9p+4ha}{16}-b\right].
\]

在边界 $a,b=0,1$ 上向量场均指向盒内，故共享初态 $a,b\in[0,1]$ 的实数轨迹保持在该盒内。配置验证已有正的 `dt_min <= dt_max`、正 `rms_eps` 和合法初态。

对 drive $v$，令 $y=\max(0.825-v,0)$、$z=e^{-y}$、$g=1-z$。call 的截断前表达式是

\[
C=g^2[A(2+z)+B(3+2z+z^2)]+D(ye^{-4y}-g),
\quad A=469/2474,\ B=2944/11133,\ D=640/3711.
\]

利用 $gz\le1/4$、$g^2z\le4/27$、$|1-4y|e^{-4y}\le1$，以及截断不扩张，得到

\[
L_c\le(3A+6B)/2+(4/27)(A+4B)+2D
=1932661/1202364<2.
\]

同样，$p=(1+3y)e^{-3y}$ 有 $L_p=3/e<9/8$；分段 hit 的全局常数为 $L_h\le3/4$。时间与输出 sigmoid 经 clip 后仍有常数 $1/4$。这些是当前实数流的界；代码常数和库函数的执行舍入归入尚缺的数值误差预算。

### 3.2 状态误差

用新门构造差分方程的齐次矩阵，其无穷范数对数范数至多 $-1/2$。drive 改变引入的非齐次项范数至多

\[
\max\{3/4,(3/4)[(3/16)2+(9/16)(9/8)+(1/4)(3/4)]\}|\Delta v|
=459|\Delta v|/512<|\Delta v|.
\]

同一演化时长 $\tau$ 下

\[
\delta z_{next}\le e^{-\tau/2}\delta z_{old}
+2(1-e^{-\tau/2})|\Delta v|.
\]

因为盒内 $|\dot a|\le1,|\dot b|\le3/4$，时长差另加 $|\Delta\tau|$。实现为避免指数界的数值认证问题，采用更保守的有理数递推

\[
\delta z_{next}\le\min\{1,\delta z_{old}
+\min(dt_{max},2)\delta v+\delta\tau\}.
\]

### 3.3 层间传播

对宽度 $D_h$ 的 RMS 归一化 $R(h)=h/\sqrt{\operatorname{mean}(h^2)+\epsilon}$，有

\[
\|R(h)\|_\infty\le\sqrt{D_h},\qquad
\operatorname{Lip}_\infty(R)\le\sqrt{D_h/\epsilon}.
\]

因此每个 drive/time/gate 线性站点的差可界为

\[
\delta pre\le\|M'\|_\infty\delta R
+\|M'-M\|_\infty\sqrt{D_h}+\|q'-q\|_\infty,
\quad\delta R\le\min(2\sqrt{D_h},\sqrt{D_h/\epsilon}\,\delta h).
\]

再使用 $\delta\tau\le(dt_{max}-dt_{min})\min(1,\delta pre_{time}/4)$。对于输出混合 $m=6(b-3/8)\sigma(gate)$，$|m|\le15/4$，且

\[
\delta m\le\min\{6,6\delta b+(15/4)\min(1,\delta pre_{gate}/4)\}.
\]

残差隐层按 $\delta h_{next}\le\delta h+|s|(\|M'_{out}\|_\infty\delta m+(15/4)\|\Delta M_{out}\|_\infty+\|\Delta q_{out}\|_\infty)$ 递推。隐层绝对界由输入投影界加各层 $|s|[(15/4)\|M_{out}\|_\infty+\|q_{out}\|_\infty]$ 得到。状态差从共享初态的零差开始，跨全部事件和层传播。

这在当前实际参数上可计算，但全局 RMS 界很保守。它可以可靠拒绝本例，不代表所有小的核心改动均能被它放行；改进紧度需证明可达域或更强局部下界，不能用已见 holdout 的最小范数代替证明。

## 4. 正记忆谱提供更强的信赖条件

一般改变核时，旧、新模式差满足

\[
\delta q_{next}\le\min\{1,\max(\delta q_{old},\delta b)+d_\rho\},\qquad
d_\rho:=\min\{1,|\rho'-\rho|/(2\min(\rho,\rho'))\}.
\]

该率差界来自 $|e^{-\rho't}-e^{-\rho t}|\le|\rho'-\rho|t e^{-\min(\rho,\rho')t}$ 以及 $\sup_{t\ge0}te^{-mt}=1/(em)\le1/(2m)$。物理 elapsed 对两模型相同；它与上节输入条件化的块内演化时间是不同变量。

若过渡核心完全相同，则每个记忆模式都由**相同**的盒内信号 $u(t)\in[0,1]$ 驱动：

\[
q_\rho(t)=q_0e^{-\rho t}+\int_0^t\rho e^{-\rho s}u(t-s)\,ds.
\]

这是密度加初态原子的概率测度积分。两率 $a,b>0$ 的测度总变差至多

\[
D(a,b)=\max_{s\ge0}|e^{-as}-e^{-bs}|,
\quad s_*=\log(b/a)/(b-a)\quad(a\ne b).
\]

证明要点：密度差仅在 $s_*$ 变号；若 $t<s_*$，总变差为生存概率差在 $t$ 的值；若 $t\ge s_*$，为其在 $s_*$ 的最大值。因此 $|q_a(t)-q_b(t)|\le D(a,b)$ 对所有时间、所有共同盒内驱动成立，**不随事件数累加**。实现继续使用上面的有理上界 $d_\rho\ge D$。

允许正谱权重改变时，memory 特征差界为

\[
d_{mem}\le2\left[\sum_j w'_j d_{\rho,j}+\|w'-w\|_1\right].
\]

权重质量使用实际存储值的精确和，不把浮点求和接近 1 当成严格等于 1。将此式代入读出界就得到可用的、依赖读出范数的率编辑信赖域。它仅适用于相同过渡核心；一般核变化使用有限事件递推。

## 5. 实际负对照与数学判定

`GUARD_QUALIFICATION.json` 的结果如下；实际配置是 32 输入、64 隐层宽度、2 层、28 输出，全部只比较共同完整数值输入历史。这不是 1B 模型的整体验证。

| 候选 | 数学上界 | 已知诊断最大漂移 | 预算 0.001 下的判定 |
|---|---:|---:|---|
| 原核心改动加补偿读出 | 2.566489584417841 | 0.05762412121937036 | 拒绝该充分界 |
| 仅 rates 乘 $1+2^{-26}$ | 1.490116118886508e-8 | 7.368311516486870e-10 | 实数界通过，仍需数值资格 |
| 仅 ACT bias 加 $2^{-20}$ | 9.5367431640625e-7 | 9.5367431640625e-7 | 实数界通过，仍需数值资格 |
| MEM 读出放大 $2^{14}$，再将 rates 乘 $1+2^{-12}$ | 3.999999999999775 | 0.1977643183145119 | 拒绝该充分界 |

最后一行是真实 Stem 的反例：很小的率改动可被大读出放大。它说明单独限制核心参数的相对变化不足以保障输出。诊断中用于比较浮点观测值与数学界的 `1e-11` slack 不是统一 roundoff 证明；实现未将任何候选标为 `production_admissible`。

## 6. 对实际浮点输出的逐事件回退

`PairedOutputGuard` 自己持有两模型的独立状态，均从初态开始，以串行锁处理共同输入。每步先完整运行旧模型，再完整运行候选，以 `Fraction` 对实际输出逐坐标做精确比较。若最大差超过预算，就返回旧模型输出；候选正常完成时仍推进其影子状态，使后续比较保持同一输入历史。候选算术失败则永久禁用该影子并继续旧模型；旧模型失败会向上传播，且不提交这一步状态。

因此每次成功返回的数值向量严格满足

\[
\|y_{released}^{FP}-y_{base}^{FP}\|_\infty\le budget_{stored}.
\]

这条声明直接针对返回的有限 binary64 数值，不假定 `exp`、RMS、BLAS 的统一误差界。它要求消费者使用 guard 实际返回的向量，而不是另行调用候选。

`PAIRED_GUARD_QUALIFICATION.json` 保留原失败：原候选在 102 行上 **102 次回退**，释放输出相对旧模型的最大差为 0；小 bias 候选在 102 行均可返回，释放差严格为 $1/1048576$。有限最大 F64 rates 在合法 elapsed $10^6$ 下触发乘法溢出的真实模型负对照，验证了候选失败回退及下一步旧状态正确延续。

这个零漂移来自拒绝全部原候选输出，**没有修好原候选**。当前统一 0.001 预算也会阻止原 +0.05 的有意编辑目标。若要允许某些改动，必须另行规定经过授权的场景/坐标预算和独立质量标准，不能在看过失败后把对应行移出保护域。

每个影子正常事件需要 **两个模型前向、两份动态状态和读出比较**，没有推理加速结论。比较条件是同一实际观测历史；若这些分数影响外部环境，未来实际观测可能改变，因此没有保证“旧模型独立运行时会得到相同闭环轨迹”。离散 argmax 仅在旧最大分数与次大分数差严格大于两倍数值预算时由该预算保证不变；语义正确性仍需任务证据。

## 7. 复现与剩余准入条件

从仓库根目录运行；在完整仓库中不需要额外的源码 `PYTHONPATH`。

```bash
python3 -m tools.hcsn.replayed_feature_edit_20261230.qualify_guard --output tools/hcsn/replayed_feature_edit_20261230/GUARD_QUALIFICATION.json
python3 -m tools.hcsn.replayed_feature_edit_20261230.qualify_paired_guard --output tools/hcsn/replayed_feature_edit_20261230/PAIRED_GUARD_QUALIFICATION.json
```

本次执行环境用已核对 blob 的只读原仓补足依赖，记录在原依赖清单。数学 guard 10 项检查通过，双前向 guard 9 项检查通过；没有重跑旧编辑器的 8 项单测，没有重新拟合 holdout。

若要完全撤掉旧模型、仅凭数学界整体验收，仍需覆盖状态传播、指数函数、归一化、矩阵乘法和读出的完整浮点误差界，使 $B+\Gamma_{old}+\Gamma_{new}\le budget$，以及对应后端验证。若采用双前向回退，仍需接入真实 owner 的原子状态、持久化及动作契约。本轮关闭的是“无法明确拒绝当前越界输出”的准入缺口；语义泛化、编辑效用和自主闭环部署仍未关闭。

## 8. 与并发合入的整网稳定性结果的关系

收尾时已核读新主线 `858c0c7a764929e712ab6c77d38cdf1699bf79e8` 的以下文件；`model.py` blob 仍为 `8f8a92a1b9516e702660f2f103d491989348666c`，执行源码没有变化。

| 文件 | Git blob |
|---|---|
| `NETWORK_STABILITY_ZH.md` | `4e99249da0ca2c864cee368dd460949cd3486b83` |
| `NETWORK_STABILITY_REVIEW_ZH.md` | `876af6cda029ef55c9052fb63586453778bed781` |
| `network_stability_bounds.py` | `d0fda7524ef6a9c4f5a6dbfa4c97e443a39b9be5` |
| `NETWORK_STABILITY_BOUNDS.json` | `94650fa8dfd25ad27de8759d9fbc222dedd7fa62` |

文件均位于 `tools/hcsn/leased_stem_20261230/`。其固定版本入口为 [NETWORK_STABILITY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/858c0c7a764929e712ab6c77d38cdf1699bf79e8/tools/hcsn/leased_stem_20261230/NETWORK_STABILITY_ZH.md)。该主线已经证明固定核心的分层乘权 max 范数收缩，给出时钟限制、条件性 `q*d+D` 编辑扰动式，以及真实 F64 相邻固定点反例。上文重复使用的门函数界、单元对数范数和归一化界是这些现有基础引理，不列为本轮新理论成果。

本轮新增的是从**实际两套参数差异**计算特征及读出漂移界、对同核心不同正记忆谱计算全时间误差、以及独立的实际数值输出回退。既有条件性 `D` 尚需另行给定；本轮对固定配置的一类编辑提供了可计算的充分预算，并保留很保守的拒绝结果。原 `network_stability_bounds.py` 的 F64 公式评估没有被替换或改写为区间误差证明。

两项 theta 结论的条件也不同：现有严格遗忘分析比较同谱的不同初态，需要相应物理时钟条件；本轮谱差界比较相同初态、相同驱动的不同谱，只约束最大差，不宣称该差趋于零，因此允许零 elapsed。真实浮点相邻固定点反例与本轮“实数界不能直接准入实际执行”的限制一致；本轮没有重跑或重新记账那项原生证据。

## 9. 离线后的恢复与独立重执行

本地执行环境随后离线。四个 Python 源文件和本说明的恢复前版本均从已保留的工具记录重建，并核对其 SHA256 与离线前记录完全相同。随后只将第 8 节末段的术语“区间证书”改为“区间误差证明”，并增加本节。

在远端 rog 的隔离工作目录中，只用 AST/literal_eval 读取已有传输包的 FILES 字典，没有执行整个旧 payload。核对九个依赖源、旧编辑器/资格脚本/测试源码、四个恢复源码及旧资格文件后，用 /usr/bin/python3（Python 3.14.4、NumPy 2.3.5，OPENBLAS_NUM_THREADS=1、OMP_NUM_THREADS=1）重新运行两个 guard 资格脚本；10 项和 9 项检查再次全部通过，stderr 均为空。

两份新生成 JSON 的完整 SHA256 **分别与离线前资格记录逐字节相同**，包括原 0.05762412121937036 坏结果、102 次回退和算术失败负对照。恢复过程没有改写旧 QUALIFICATION.json 或 editor.py，没有重跑旧编辑器单测，没有激活模型。恢复环境与每项哈希核验见 [RECOVERY_QUALIFICATION.json](RECOVERY_QUALIFICATION.json)。

复现时使用仓库中的原命令即可；若要比对本次逐字节记录，应同时匹配依赖源码、NumPy/runtime 身份和上述线程环境。平台及数值库差异可能改变模型身份或末位结果，不能在不同环境中盲目要求相同文件哈希。
