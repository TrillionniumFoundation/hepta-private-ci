# Stage 2 独立数值审阅

固定源提交：`a960f330c058fad10defc57fe0fc1cca7446b518`。本次通过独立 audit ref 抓取四个源/测试文件至 `stage2_snapshot/`，逐文件校验 Git blob SHA 和 SHA-256；抓取时与作者工作副本完全一致。没有改库。

## 验收结果

**历史五路径的值与全部边界节点梯度对照通过；此前的失质量和单段非法概率问题已修。另发现极小扩散下，有限且准确的前向值仍可伴随错误/非有限反向梯度，因此该版本不能宣称对所有有限正 sigma 都有可靠梯度。**

环境为 Python 3.12.16、Torch 2.16.0+cpu、NumPy 2.3.5、SciPy 1.17.0。执行器为 `/workspace/scratch/db834df99332/.venv-hcsn/bin/python`。

### 1. 历史同路径回归

对 `f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1` 的 `research/hcsn_hx_wire_20261214/moving.json` 固定五个路径，分别用 128、256、384 节点、cutoff=3、discount=.7 重新计算 NumPy/Torch 值及 Torch autograd 梯度。旧 Monte Carlo 数据没有重跑，也没有把相容性检查称为新独立确认性实验。

| 项目 | 结果 |
|---|---|
| 五条 F 落在历史单调积分区间 | 5/5 |
| 五条 F 与旧 Brownian bridge 同时 Hoeffding 区间相容 | 5/5 |
| 30 个非初始边界节点梯度与旧同时 Bernstein 区间相容 | 30/30 |
| 五个整条斜率方向梯度与旧同时区间相容 | 5/5 |
| 三个线性路径与解析斜率梯度最大差 | `5.84e-14` |
| NumPy/Torch 值最大差 | `1.11e-16` |
| 128→384 节点边界梯度最大变化 | `2.43e-14` |

cell0 的 F=`0.56758673518739`、G=`0.38116279006296`；cell1 的 F=`0.43849515556721`、G=`0.20983583226405`。完整梯度、物理参数梯度、平移一致性及尾部诊断见 `stage2_independent_review.json`，来源见 `historical_moving_boundary_cases.json`。

### 2. 前次 P1 修复复核

在 flat boundary、times=`[0,.1,.2]`、initial=.2、drift=0、nodes=128、cutoff=3 下，sigma=.01/.001/.0001 的原静默失质量问题，NumPy 和 Torch 现在都抛出 `ArithmeticError`，不再返回看似有效的概率。

单段 `[0,1]`、boundary=`[0,0]`、initial=.2、drift=-.2 的极小 sigma 前向值已由 erfcx 和贴现根的有理化稳定下来，不再直接返回此前的 inf、负概率或 1.5。单段路径也经过质量检查。

发布的两个 unittest 文件在独立 snapshot 运行：**13 tests，8.274s，全部通过**。质量守恒检查是必要的一致性检测，不是 Gauss–Legendre 误差严格上界；完整概率与梯度精度仍需要其明示参数域和网格细化证据。

## 新发现：极小 sigma 下的梯度退化

仍在上面 x=.2、mu=-.2、T=1 的单段模型，初始状态严格在 boundary 之上，并非初始接触点。用 120 位 mpmath 的解析表达独立求导：

| sigma | Torch `dF/dsigma` | 高精度解析值 | Torch `dG/dsigma` | 高精度解析值 |
|---|---:|---:|---:|---:|
| `1e-3` | .997337001174 | .997337001169 | 1.191662744907 | 1.191662744899 |
| `1e-5` | .997355701698 | .997355699134 | 1.188683808787 | 1.188683653701 |
| `1e-7` | .998578803723 | .997355701003 | 1.189265261574 | 1.188653545208 |
| `1e-9` | 0 | .997355701004 | 0 | 1.188653244092 |
| `1e-10` | 0 | .997355701004 | 0 | 1.188653241354 |

到 `sigma=1e-100`，Torch 的 `dF/dsigma` 为 NaN；到 `1e-200`，F/G 的 sigma 梯度均为 NaN，前向输出仍通过检查。完整 JSON 将非有限值存为字符串而非非法 JSON 数字。

两个独立的消减来源需要区分：

1. 原生 `erfcx` 反向涉及大参数下的相减；稳定前向并不保证稳定反向。这里的 contact case 解析式为 `F=.5+.5*erfcx(sqrt(2)*x/(sigma*sqrt(T)))`，其 sigma 导数趋于 `sqrt(T)/(2*sqrt(2*pi)*x)`，不是零。
2. `root=hypot(mu,sqrt(2*q)*sigma)` 在小 sigma 下舍入为 `abs(mu)`。随后 `(x-root*T)/scale` 丢失一个 O(sigma) 的 standardized correction。在 sigma=`1e-9` 时 G 前向绝对误差约 `6.93e-10`，虽然其概率质量检查仍然通过。

建议使用可微的大参数 `log(erfcx)` 渐近表达或稳定解析梯度，并在构造 standardized distance 之前保留有理化的 `root-abs(mu)=2*q*sigma^2/(root+abs(mu))` 增量。`0640b7a.../research/hcsn_free_boundary_20261214/renewal/first_passage.py` 已明确解决相同的小 sigma 增量问题，可作为来源对照。另一种有界接口方案是明确且检验训练参数域，但不能把未经检验的 sigma floor 解释为全域数值闭合。

这项剩余问题不推翻本次正常域五路径对照，也不影响“确定性分段线性 killed-semigroup 可导”的数学结论；它限制的是当前 binary64 实现对极小扩散训练梯度的支持范围。

## 可复核产物

- `stage2_snapshot/source_manifest.json`：固定源身份。
- `review_stage2.py`：独立复核脚本，不导入旧 Monte Carlo 程序，不改源码。
- `stage2_independent_review.json`：全部新计算及旧对照。
- `historical_moving_boundary_cases.json`：固定旧五路径及风险/梯度区间。

本次未新增训练、未验证随机反馈联合 law、未声称金融非线性带来任务收益，也未改变原研究 blocker 的状态。
