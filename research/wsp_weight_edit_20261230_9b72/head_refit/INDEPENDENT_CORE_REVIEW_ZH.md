# Head ridge 数值核心与合成资格：独立审查

2026-12-30。这里只读本地源码与已完成的合成资格；审查者没有启动任何新运行，也没有读取远端检查点或真实数据。

## v1 绑定与结论

| 工件 | 字节 | SHA-256 |
|---|---:|---|
| ridge_math.py v1 | 17,741 | cdd399d38795f4b4bccd139ad34c6717f4251b712c4a9d3ad1f7e52d70b7c826 |
| test_ridge_math.py v1 | 11,801 | 5dda85535bf84761048046e379774f6edb628c956a45e58791ae360e2da53cb5 |
| QUALIFICATION.original.json v1 | 2,858 | a71e20d0150ec1fd1a2ab43a50742f78e0d5c8bb3aa5e3ba6d4361368b1148eb |

**数值方法主体与八项已执行资格一致，但发现一个应在科学协议冻结前修复的输入契约缺口。** 作者已接受并安排保留 v1、以新 SHA 实施 v2 的必要资格；本节不把待修改源码视为已通过。完整求解入口、数据绑定、预算和候选回放不在 v1 核心文件内，仍需另审。

### 已核对的实现

- 先冻结 FP64 D_f 与 r_f；其中 r_f 是 `FP64(t_f−FP64(Xθ0))`，不是无限精度实数 atanh 目标。精确 Fraction trace 针对同一冻结 dyadic X/D_f，λ 向上舍入。bias 与 64 个 hidden 坐标共同正则化增量。
- Group masks 使用有效 prefix；同组一次 Gram、各 γ 一次 Cholesky、多 RHS 求解。完整六 γ 网格加固定置换负对照为每臂最多七倍组数，总上界 1,792 次分解。
- head-LOO 正确使用固定增量目标 r_f 的删行公式，再加固定 baseline_matmul_FP64；删行不重新归一化、不重新计算 λ。评分使用原 PCM target 与有效长度。六 γ 中任何资格失败均抛出，不删除失败 γ；2^-44 平局范围选择较大 γ。
- 每组步长向下舍入至不大于 `1/[2(τ_up+λ)]`，对应无 1/2 的 J。算法明确是 block-preconditioned full-batch autograd GD，同一 512 步轨迹保存 128/512；逐步检查数值目标不增，不按新评价结果早停。
- 固定 SHA 排序置换只改变训练 h，保留 target/长度、用新 X′ 重算 τ′/λ′、沿用所选 γ。常量与其余拟合候选保留无支持坐标的原参数字，零输出是独立控制。候选使用实际 FP64 `θ0+Δ`，其完整模型效果需独立回放。
- solve residual 只针对已舍入并对称化的数值 A/RHS，是浮点诊断。精确 X/D_f/λ 的条件数界不能升级成已舍入 Gram 或 BLAS 的全输入认证。

### 具体缺口：lengths 的双重语义

v1 `prepare` 先对 lengths 元素调用 `int(x)`，用于 D 与分组；随后 mask 和最终除法仍使用原 lengths tensor。非整数浮点值如 1.5 会被前者当成 1，而后者仍允许 j=1 的坐标并按 1.5 归一化，导致分组解与被评目标不一致。v1 没有拒绝这种 dtype，因此这是可由源码严格构造的不同目标风险，不是一般风格建议。

修复要求：将长度明确绑定为 CPU int64、无梯度，且全部在 `[1, columns]`；在创建 li/D/mask 前拒绝不合约输入。新增针对非整数／整数浮点 dtype 与零／越界长度的合成拒绝检查即可，不需读取真实数据。作者已接受；v1 的通过结果继续保留，不能覆盖为 v2 资格。

### 计数澄清

v1 `hat_LOO_output_coordinates` 累加的是有效被评分坐标，而实现对 n 行全部计算 tanh。它不能作为实际 tanh 元素数。已建议保留 scored 计数并单列 `n×组宽` 的实际 tanh 计数，以及完整无梯度 objective 调用数。主要稠密 FLOP 估算不含这些额外诊断操作，应继续标为主项而非完整实测总量；作者已接受此修正。

## 已完成 v1 合成资格的独立核对

原结果的 source/test SHA 与本次读取的源码吻合，状态 PASS、8 tests、0 failures/errors。精确有理参考为独立 Gauss 消元，未复用 Cholesky 解法；5 次 exact reference solve 的最大参数差为 `1.7763568394002505e-15`。固定 λ/D 的 14 次显式删行重解与 hat-LOO 总分之差为 `1.7763568394002505e-15`。良态 fixture 的 GD512 与直接解最大参数差为 `2.220446049250313e-16`。

完整 fixture fit 的分解 28、Gram 8、linear solves 52、autograd 512；整个八项资格共分解 41、Gram 36、linear solves 68、autograd 1024，另有一次显式梯度核对。这些计数与源码路径相符，没有把两次独立合成 GD 轨迹误算成一次。

结果声明 checkpoint/capture/model 调用均为 0、未读 validation/test/external inputs；fixture 源码确实只构造公开小张量。Python 3.12.3、Torch 2.9.1+cpu、单线程；测试体 wall `0.1202091219893191 s`、CPU `0.11042761599999995 s`。计时在 imports/线程设置后开始，不能把该数值当作全部进程启动与暂存成本。

八项通过支持这些固定合成输入上的实现正确性，不证明任意检查点、所有浮点输入或真实 tanh/NDU 目标的全局最优。待 v2 修复与新资格收回后在下节追加独审结论；在此之前不签发真实科学矩阵通过。

## v2 修复后复核：当前结论

**v1 长度契约缺口已关闭；v2 核心、九项合成资格及冻结 TRAIN-only 求解入口通过独立静态审查。没有发现阻止一次预声明 TRAIN 求解的代码缺陷。审查者没有执行该科学任务；五组完整回放另审。**

| 工件 | 字节 | SHA-256 |
|---|---:|---|
| ridge_math.py v2 | 18,354 | 87df4c86c16c6d13b1a182857c848074f2dd43b000e0d0cea5a5a97c264e7599 |
| test_ridge_math.py v2 | 12,293 | 5cc3191aa38ffd64d805124b0c59679eeda0278ce06d663b3ac8268c933795ff |
| QUALIFICATION_V2.original.json | 3,241 | 0a97f904cd7d2381435168596a5ccdb4ac3033f818057cd54245a4ca808185e9 |
| run_head_solve.py | 18,728 | 8be0a33e3d69198197521bd64772cbd96a7587cab949d9910b3716ef2c625946 |
| SOLVE_PROTOCOL.declared.public.json | 10,031 | e09f7fe730132890668dff3da400bf1af82ef49e15c6ba2e99fd89ad0e92b5d4 |

独立比较 v1/v2 全文差异，新代码在任何 li/D/mask 构造前要求 CPU int64/no-grad 长度。新增拒绝资格实际覆盖 fractional float、integer float、int32、零和越界长度，9/9 通过；原 v1 源码和资格保留。结果中的 source/test SHA 与实际文件匹配，精确参考／14 次删行重解／良态 GD512 的误差与 v1 相同。

新增成本计数可独立复算：小 fixture 完整 fit 为 102 个 scored 坐标、150 个实际 tanh 元素、5 个 constant atanh、523 次 J forward；九项资格总量为 119/175/5/1043、1024 次 autograd。v2 测试体 wall 0.15321049399790354 s、CPU 0.1496437020000001 s，原 checkpoint/capture/model 访问仍为 0。七个源文件均匹配冻结协议 pins，纯 AST 解析全部通过，没有执行模块。

## 求解入口、数据版本与预算

入口绑定原 A/B/C 协议和结果，实际 CURRENT 的完整 tensor/generation/文件身份，以及 A/C 完整 Predictor 的 h/z 缓存。target/source/lengths 绑定原 TRAIN；长度明确构造成 int64。拟合副本之外的原 tensor 对象、版本、字节及原文件均前后核对，没有 Predictor 构造或调用，没有 E/validation/test 质量选择。

对总 mask 组数 G，六 γ 直接网格与一次固定置换严格为 **7G 分解、2G Gram、13G 线性求解**。四臂 G≤256，所以 1792/512/3328 上限正确。

- `hat_LOO_scored_coordinates = 4×6×219723 = 5273352`，其中每臂原有效坐标和 219723 由 capture 校验实际绑定。
- `surrogate_objective_forward_calls = 4×(6+512+1+1+2+1) = 2092`：六 γ 的 J、512 次梯度 loss、最终 J、direct J、两快照 J、置换 J。
- 四臂 autograd 为 2048；target atanh 为 `4×2×64×4096=2097152`；精确 trace 平方项为 `4×2×64×65=33280`。实际 tanh 与 scored 计数已分开，额外无梯度 J 没有遗漏。

24 个完整 W/b 文件共 **51,118,080 字节**；四臂诊断各不超过 2 MiB，合计最大 **59,506,688 字节**，小于继承的 **67,108,864 字节 private cap**，有 7,602,176 字节余量。每文件 2,129,920 字节也小于 8 MiB 单文件上限。Output 初始化还要求 128 MiB 可用空间。

实际写入采用新目录、O_EXCL/O_NOFOLLOW、文件与目录 fsync、读取回验。只有全部四臂及 postcheck 成功才发布成功候选 manifest；失败保留部分结果且不发布可接受的成功 manifest。原 checkpoint 从未写入。全部候选参数 SHA 在任何新完整 Predictor 质量矩阵前冻结。240 s 内部 deadline 与 270 s 外层 envelope 一致；未为了时长扩大步骤。

六 γ/LOO 搜索成本全部显式计入直接选择，GD 同时披露共享搜索与追加512步成本，不声称等总预算或替代全模型 BP。以上是代码和现有合成证据审查，不是24个真实候选已经生成的声明。

## 解释边界与待审回放事项

1. **条件数界是每个 mask 组的界。** 协议 `surrogate.condition_bound` 的简写须读成 `κ(2A_g)≤1+1/γ`，不能宣称整个未经预条件的多输出 Hessian 也有同一条件数界。取两行 h=0、长度1和2，两组 trace 分别3/4和1/4，则整体分块 Hessian 的条件数为 `3(1+1/γ)`；每组界仍成立。代码使用按组步长，故这不是求解代码故障，不需改变冻结算法；发布说明应保留这个数学范围。
2. **capture_loads=4 指用于解算的张量构造次数。** 旧 helper 还校验 capture 内容，前后 inventory/postcheck 还读取字节。不能把4解释为文件总 open/read 次数；额外校验包含在实际 wall/CPU。CURRENT_loads 同理指反序列化次数。
3. **候选方法条目的 generation 仍是来源 CURRENT generation。** 此字段可绑定来源，不能冒充修改后模型 generation。五组 replay 必须用完整 payload SHA 标识候选，明确实际执行 generation 和恢复身份，不能借原代号复用旧内部状态。此项应在回放入口另审。
4. **真实质量仍未获得。** v2合成通过和TRAIN求解静态通过都不证明任何实际候选优于zero/constant/GD，也不证明真实NDU全局最优或新数据泛化。审查者未派发科学任务、未修改冻结协议；完整五组回放的源码及实际结果须独立审核。
