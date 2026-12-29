# 薄模块与未来执行 owner 的接合

## 1. 接口范围

source/uniform_extension.py 不导入 parent 数值核。grid_bounds 接收各锚点已有效的 outward backup 行、critic 值、覆盖半径、连续模量和收缩常数；它只返回 U9–U14 与 C8/C9 的精确有理算术。c10_lower 接同任务/根的两方 C9 residual，返回原 C10 下界。输出明确标记 physical_or_statistical_premises_validated_by_this_helper=false。

它不依据调用者给出的常数自动证明物理 kernel、数据独立、覆盖、合法动作或函数类包含关系。真实前件必须由 source/数据/模型边界另行固定。baseline 的 fixed_actions 必须覆盖全部锚点，并保留 a0，不因校准结果改成 STOP。

source/continuous_task.py 定义本次声明的公共一维任务、两个准确有理函数、合法动作和 nearest-anchor 规则。模块没有顶层采样或求根；sample_joint_index 只能由未来 owner 的显式菜单调用，并先在同一 Work 上计费。这里只存在一个原联合 draw，没有按分量独立重配。

## 2. 数据格式

所有精确分数采用 {numerator: 十进制整数串, denominator: 正十进制整数串}。anchor/action/critic/source/菜单与数据批次分别带身份。输入来自父 P160 行时，lo/hi word 必须先按其真实 2^160 分母转换，不取 midpoint。

有限数据输入：

- 9 个 anchor，3 个采样 action，2 个 n，2 个 frozen critics。
- 54 个 raw byte 文件，每个恰 n 个原 joint indices。
- 108 条 moment/backup 行。
- 4 个 policy/bound 报告：每 n 两 critic；baseline 指定 a0，candidate max-lower。
- 54 条解析网格 reference 和 48 条 off-grid reference，前者跨两个 n 复用。
- 2 条根 s=1/3 的 C10 下界；不执行 adoption。

每个 raw 文件原始返回字节必须先持久保存，再供两个 critic 消费。一个批次中途失败，仅保实际返回的前缀与首错；不能补采同一 key 或丢弃坏批次。相同 raw samples 供两个 critic 不要求跨 critic 独立，但本批原 draw 的条件 IID 是概率前件。

## 3. 确定性阶段顺序

1. 验源：固定 task、critic、profile、parent calibrator 与 P160 包的共四个 Python 文件、几何覆盖证明和源清单，建立同一 Work 与总起点。所有输入常数与 budget 先写冻结原件。
2. 校准：按 n64→n4096，anchor0→8，a0→a2 固定顺序采样。每批 raw 先保存；对 baseline→candidate 两函数用同一 raw 作 exact moments 和原 calibrated_backup。原 log10 精确门照常执行，失败停止。
3. 选策略：只读全部区间，baseline 仍 a0，candidate 依 g1 逐锚点 max-lower；完整写 POLICIES_FROZEN。用已证 r、Lg、L 和 q 调用薄 grid_bounds。把结果和策略一同冻结。
4. 解析审计：此时才计算已声明模型的精确 mean/variance 及 P160 真 Tg。参考网格54项一次保存；off-grid48项一次保存。两批分别比较对应 confidence events 与数值包围；统计 false 与 refuted/unresolved 原样保留。
5. 根比较：用原 C9 外界与准确根 critic 读数报告 C10。连续域 V* 和 Vπ 没有被此 reference 数值求解，不能写成实际最优值实测。
6. 后核与收口：同一输入和 source 首末 pin、真实计数、全部原件和首错/后错、raw 前缀以及单件/总 IO 帽。单归档超上限停止，不通过拆分规避。

模拟器采样时必然消费自己的生成律；“后开启”指解析真矩和 reference backup，不虚称 sampler 不知道其生成机制。两个 critic 固定在源中，所以本菜单没有新训练与 train/cal 混用。

## 4. 实际 owner 尚须单独冻结的内容

本次请求是定理与可实施未执行规格，不创建另一个未经审阅的 cloud owner。未来派发前仍须固定：

- 确切 Python/runtime，完整本次私有 source/manifest/request 与实际 profile 字段；
- 正常部署和 create-only output root，所有输入 bytes/hash；
- 原 sampler 返回前缀与 P160 started/returned 的保存顺序；
- 父 Work 的同一实例、时间/CPU/整数/IO 硬帽与原始日志；
- R349 V2 已修的首错 callback、独立 closes 与 summary/archive 次错保留。

可以按 R349 V2 的维护层机械派生，不能原样把旧 driver 当成这份新菜单。原 10 fault cases 只测维护错误路径；既不证明本菜单数值结果，也不替代实际云环境身份。

## 5. 保证范围

数学结论依真实 kernel 的 LP、冻结函数 Lg、完整动作合法性和覆盖前件。当前 synthetic task 可纸面给出这些前件；真实高维 encoder 任务需要实际受控充分性或明确的 backup defect。状态抽象经验准确、低训练误差或少量 off-grid 通过均不够。

执行时所有未完成、首错、负收益、过宽界和不确定状态都保留；不改变 n、常数、risk/cost、网格或策略以得到通过。本包 0 candidate import、0 sampling/solver/interval/model/H。

