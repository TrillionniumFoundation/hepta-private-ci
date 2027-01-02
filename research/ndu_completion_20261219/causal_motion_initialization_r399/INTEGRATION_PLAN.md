# 最小接合计划（未执行）

## 先后关系

第一优先仍是 Root/audit 已授权的保存 STEP100→COPY validation 组合检查。新 ridge 提案不预设其方向失败。现有原 video run、global RGB residual 失败和任何未知任务都不重放。

本提案只新增 proposal/causal_ridge_motion.py；不修改当前 local_motion_hcsn.py、训练 owner、旧参数文件或 source freeze。没有新正常请求、stage 请求、模型执行或测量。

## 三个分离的候选

| 候选 | 初值 | 生成 | 可训练部分 |
|---|---|---|---|
| COPY | 最后观测帧 I3 | 四次重复 | 无 |
| 固定运动 M | I3、四帧估计的 d0 | 四次固定逆向 warp | 无 |
| 后继 HCSN Q | 原两 cell、I3、d0 | cell 三次推进；每步 prior+residual warp | 原 stem 活跃部分和 flow_head |

当前源码只实现中间一项和其 prior，不冒充 Q 已集成或实际通过。原 STEP100 可作为另一已有候选；其小权重收益由保存数据决定。

## 后继 HCSN 的精确修改位置

1. 对照原模型 f57824428cd3b5532d38078fe009cd8016ade2dcd8ce4f27876f3a2c7b99246c，在 MotionCarrier 增加 prior_flow 字段，形状 B×32×32×2、CPU float32、有限且每分量在 [-1,1]。保留 cells/frame/horizon。diagnostics 可作为额外输出而不必进入最小递推状态。
2. initialize 在原四帧 context_domain 之后调用一次 estimate_motion(context)，再执行原四帧 stem。不改时间顺序，不把未来标签/损失传入。carrier 中保存 prior.flow 的私有副本，不对共享先验做原地写。
3. validate_carrier 同时检查 prior 的 batch/shape/dtype/device/finite/box。旧 cells 的真实身份和数值守卫全部保留。
4. decode 保留原 state、flow_head、有限检查。将旧 flow reshape 之后的值作为 residual，执行以下明确的候选规则：

    residual = D_res * tanh(raw).reshape(B, 32, 32, 2)
    flow = (carrier.prior_flow + residual).clamp(-D, D)
    applied = zeros_like(flow) if disable_motion else flow
    grid = base_grid - applied * (2/32)

   随后保留原可微 F.grid_sample 和输出有限检查。D_res 若使用 1 必须进新合同；若采用别值，不可静默调参。这里只规定规则，未实际修改旧源码。
5. advance 仍只接 predicted 和前帧/cells，原三次次数不变，显式携带同一个 prior_flow，不重估计四帧，不从未来 target 更新。
6. 当前提案的 fixed_backward_warp 和 fixed_motion_candidate 都在 no_grad 下；它们只供固定 M。不能把它们当作 Q 的可训练 decode，否则会切断已经存在的梯度链。
7. 原 parameter_manifest 的 2034/1490 参数计数在“不加新可训练层”的改法下应保持，但新 source/profile、carrier 字节、prior 构造、warp/混合与真实计量必须更新。旧 13795328 仅是 dense Linear MAC，不能拿它给新增算子全包计费。
8. 原资格里“零头=COPY”的断言必须在新 profile 下改为“零 residual 头=固定运动 M”；COPY 仍独立保留。原零头干预结果不可转授新 profile。实际集成须检验新梯度语义和边界饱和，不以本文替代资格。

## 初值的语义

这是扩展状态编码器：E(context) 同时输出合法 HCSN cells 和显式几何场。没有把像素位移直接塞进未核清语义的 b/ready 分量。原 token 已含时间差；几何先验是显式化归纳偏置，不是增加了新的观测信息。

若未来改为把 flow/confidence 拼接到原 54 维 token，则输入层和 checkpoint 兼容性都发生变化，属于另一个版本，不应和此最小提案合并。

## 验证集与费用接合

先固定候选，然后使用保存的或一次新正常生成得到的 validation 输出，计算每个 window 的 c、B、A 与组约束。保留所有 window 的配对，不用总体平均代替风险所需的分布。

MSE 最优权重、风险敏感 Phi 最优权重、带 activation 费用的最优模式是三个需按其各自目标求解的问题；不能把第一个结果直接改名成全局 NDU 最优。使用既有 risk/activation 理论时继承其 payoff 范围、单调条件、统一 H 与费用单位。

COPY 模式不需要 ridge；任意非零 M 权重通常需要完整 prior 和四次 warp。除非实际执行方式支持按权重缩减工作量，否则不得按 w 比例打折计算费。若 M 与 Q 共享一次 prior，应在同一实际计算图中只计一次共享部分。

## 后续实际前必须补的具体内容

- Source 与正常 owner 的完整冻结、精确参数、同一 validation/test 划分、严格数据流；
- machine 浮点有限性及盒-QP/warp 的实际资格，不宣称本 SOURCE_ONLY 已测；
- 新算子的 CPU、线程、内存、时间与完整费用计量；
- 新候选的真实质量与相对 COPY/STEP100 比较；若重用 validation 反复研发，测试报告须明确该选择过程；
- 未来运动/遮挡假设与实际误差的校准。

这里没有新增“定时续研”任务，也没有新大菜单。是否需要运行新模型，取决于现有保存输出组合能否先解决实际质量问题，以及 Root 对新版本的正常准入。
