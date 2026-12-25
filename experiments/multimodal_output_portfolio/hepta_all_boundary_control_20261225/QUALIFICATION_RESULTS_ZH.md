# all8 受控训练首次资格结果

**首次科学资格执行通过。本报告只覆盖人工资格，不报告新的 32-run 训练结论。** 资格绑定源码提交 `47f47a91152ccacad4de113a776370326c1e2c13`，使用原 teacher 和三个人工观察，不读取 benchmark 样本。科学脚本 wall 为 **51.255582679 秒**；包括启动与收尾的外层 wall 为 51.674999055 秒。第一条工具调用在 dispatch 前被中断，没有科学进程；实际成功的是唯一一次已 dispatch 的资格运行，原 `LAUNCH.json` 保留该区别。

源码先发布、再执行。独立代码复核也在执行前通过，范围为 core、adjoint、static、lazy 和部分 validation/qualification，记录 SHA 为 `975942f2affc7ddb23f07da62a1d96bf3adf04baaf0f4af57cd99c7f81dbff31`；不把它扩大为所有 runner 的全仓审计。

## 1. 数学与实际算子接线

| 检查 | 首次结果 | 范围 |
|---|---:|---|
| joint/input/lower-coordinate/visible-copy 双步长比较 | 46 项通过 | 覆盖全部 9 参数块及两条输入路径 |
| 七条静态路线分别训练的梯度比较 | 126 项通过 | 每条路线全部 9 参数块 |
| 172 项最大 scaled error | 1.249459192998557e−11 | 分母为 `1+abs(analytic)+abs(central)`，不是相对导数误差 |
| 七条路线独立重放状态/输出 | 最大绝对误差 0 / 0 | 原真实 QVI，不重用共享树的中间状态 |
| 210 个显式 token/path 联合原子 | loss 误差 1.1102230246251565e−16 | 3 个 context × 7 路线 × 10 token |
| 固定路线省去 controller 的 CE 平移 | 最大误差 5.551115123125783e−17 | 同一终端律，保留全部真实 tick/head 费用 |
| 故意遗漏 score、actor-state/input、lower4 cotangent | 错误 0.00245017 至 0.00645385 | 负对照被独立差分暴露 |

完整梯度保留全部 8 边界的 `2/SPAN` cotangent、6 条真实 segment 的反向传播、所有 child 的 400-state cotangent 之和，以及唯一一次初态反向调用。静态路线的 actor 参数梯度为零；实际推理静态分支也没有调用 actor。decoder-only 的 lower-boundary 路径另有非零方向资格。

## 2. 饱和 encoder 的限定资格

raw=+20、−20、+40、−40 的稳定 tanh 局部导数，与 90 位 mpmath 参考相比，最大相对误差为 **7.807315090900311e−17**。真实 ResetDeposit→all8→decoder→reward 完整局部链的 encoder-bias 梯度，最大相对误差为 **2.5145064616554776e−16**。同一点的 `1−rounded_tanh(raw)^2` 负对照为 0。

参考使用存储 F64 常数对应的实数光滑延拓。这项结果不声称浮点舍入映射可微，也不声称 F64 有限差分可以分辨已经饱和的前向变化。一般工作区的独立差分和饱和区高精度参考是两个不同资格。

## 3. lazy 推理和严格续训

20 个执行用例与 8 个非法请求全部通过。用例包括 sampled 强制覆盖全部七条路线、同一 cohort 的七种终止路径、静态 bypass 与独立 greedy 候选。混合 cohort 实际执行 160 个 tick-examples、17 次 controller 调用；根据所经路线收取 4/21/38 动态单位，静态为 3/19/35。非法请求在 `initial_state`、`step`、actor 和 decoder 之前被拒绝；不扩大为此前未运行纯 encoder 的声明。

joint 和 static_AB 两个人工模型均执行了连续 240 次更新，并独立执行 120 次、写入 NPZ、读取后继续 120 次。参数、Adam m/v、global step、固定 base bias、normalizer 与完整数值 history **逐字一致**。时间值单独记录，不属于数值 history 比较。重新把 m/v 设零的负对照在随后三步导致最大参数差异分别为 0.04043064255195228 与 0.04052237038205836，因此该检查确实暴露重置优化器的错误。

旧 profile、旧 readout、错误 source identity 与错误 checkpoint SHA 的四类准入也被拒绝。人工续训 checkpoint 使用独立 synthetic identity，不伪装成真实 benchmark 模型。

## 4. 参数映射与候选评价管线

人工直接模型到真实 ResetDeposit 的参数映射，深度 0 最大 logit 误差为 1.5265566588595902e−16、feature 误差为 2.1510571102112408e−16。该人工矩阵的 all8 Jacobian rank 为 5；旧 upper4 重复读出的 rank 至多为 4。没有读取两份真实 warm checkpoint 或 benchmark 行来挑选这个资格样例。

物理 PNG/token 评价管线实际构造 cold58、warm59、合并117 个人工候选，其中113个为静态，验证预先固定的候选顺序和经验基线包含性。这里模型初值都是人工构造，**没有预测性能比较结论**。

随机费用反例还显示：先求 net CE 再加平均费用会产生约 **0.0001530937471879712** 的误差；逐原子撤销实际费用再求 CE，得到约定的 gross quality 0.6。真实研究仍按含完整费用的 root CE 选择，gross/common-work 只作诊断。

## 5. 原件与后续边界

原 `qualification.json` SHA256：`e3d61dd693b48f9d0e265c6c19815e465f89d0339ad7933f3f2fd66d1bab491a`。

原 ZIP：`all_boundary_qualification_v1.original.zip`，675470 字节，267 个原始文件；SHA256：`b7224ae5fbd83c4a3659bbb5fcd70c824e91402b1465dd381add68dacde051c1`。ZIP 每个条目都与原文件逐字核对。完整 ZIP 已保存到 Library，原本地文件及已验证的 Library 身份属性保留。由于它超过仓库既有 512000 字节普通 blob 门限，Git 只保留 receipt、stdout、stderr、执行记录、清单与 `results/qualification_v1/ORIGINAL_ARCHIVE.json` 归档指针；没有改 allowlist 或拆块。

该通过结论允许继续已冻结的 32-run 研究；不证明 Adam 全局最优、自然媒体生成优势、连续时间总体 NDU 最优性或全部项目 blocker 关闭。原 16-run 两个 seed 都由强静态候选胜出的负结果继续保留。新研究不因为看到该结果而调整 seed、更新数、价格或候选规则。真实 32-run 的资源、训练结果与全部候选表现必须另附原件报告。
