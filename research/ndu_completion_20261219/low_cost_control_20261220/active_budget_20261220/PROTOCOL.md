# 活动预算与价格前沿：冻结模型的机制诊断

## 问题、边界与发布顺序

已有 joint digits 实验在 `prior_digits/hepta-ndu-joint-20261220/src/model.py`、`src/train.py`
实现并执行了 θ、φ 联合训练。本实验不重复那项工作。后续 raw 与 preconditioned 低费实验冻结三个
joint θ，仅训练各自九个 φ。本目录重新使用这十八个低费 actor、三个原始 actor 和三个生成器，
检查真正生效的预算门、控制调用责任及固定策略的价格响应。

原 B=18,000 高于低费最长路线 14,496 和原 actor 最长路线 16,992，没有排除五条路线。
`FrozenGenerator.tree` 还要求完整五路线菜单能够容纳，直接改其全局常量不能实现本实验。
因此新预算接口、真实单路径执行器、资格和源身份均放在本目录；所有既有源码保持不变。

**正式顺序：完成源码与协议审阅 → 生成 SOURCE_FREEZE.json → Git 发布全部文件 → 资格 → 正式诊断。**
本协议写入时没有执行本目录的模型资格或正式诊断。冻结前允许 AST 检查、元数据核对和纯整数推导；
这些不是模型资格结果。任何失败均保留原日志、退出状态和部分产物，不调整预算、价格或策略后覆盖重跑。

本实验不训练参数，不读取既有 test 或 external writers 的输入/标签，不替代已冻结外部验证，
不提供新增未见样本、bootstrap、置信区间或全局控制最优性证据。已有同机墙钟实验另有协议；
这里的价格仍以原 Linear MAC 为单位，不把那些计时结果事后改成训练价格。

## 固定对象与坐标

Seeds 固定为 `1103,2207,3301`。每个 seed 的候选为：

- `raw_confidence, raw_state, raw_blind`：原低费训练的三个 96×3 线性 actor。
- `pre_confidence, pre_state, pre_blind`：预条件训练后保存到原特征坐标的三个 96×3 actor。
- `original`：joint checkpoint 的原 93→16→3 actor。
- `static_STOP, static_T, static_TI, static_I, static_IT`：执行完整预定路线，不调用 actor。

全部 actor 使用已在原 validation 选择的 greedy 模式；不按本次结果重选模式。文字生成仍抽样。
低费 actor 每次固定记 288 Linear MAC；state/blind 的零特征不使 dense 矩阵乘法自动免费。
原 actor 每次 1,536。动作排序和并列处理保持既有实现：对合法 softmax 概率用 `argmax`，
索引次序 STOP、T、I。非有限分数直接失败，不替换模型或算术实现。本目录不调用 HIA。

特征第 92 位（从 0 开始）明确为 `(B−spent)/18000`。分母保留原训练的固定资源单位，
不改成当前预算比例 `(B−spent)/B`；实际整数 B 另用于 admission 和动作合法性。
原模型只在 B=18,000 训练，本实验不能说模型已学会多预算控制。
同一合法菜单内，改变这个坐标也可能改变冻结 actor 的行为，必须保留其收益下降。

## 真实费用与 admission

初始 encoder、text head、image head 共 5,792；T refiner 3,200；I refiner 4,928。
下表费用包括初始生成、真实控制调用与后续 STOP，单位均为 dense Linear MAC。

| 路线 | static | 288 actor | 1,536 actor |
|---|---:|---:|---:|
| STOP | 5,792 | 6,080 | 7,328 |
| T | 8,992 | 9,568 | 12,064 |
| I | 10,720 | 11,296 | 13,792 |
| TI、IT | 13,920 | 14,496 | 16,992 |

Dynamic admission 必须容纳初始生成和第一次 actor；不足时在任何 Linear 调用前拒绝整条请求。
它不会免费输出初稿或自动切换成 static_STOP。B=5,792 时两个 actor 家族均拒绝，而 static_STOP
可以完成；B=6,080 时低费 actor 可完成，原 actor 仍拒绝。这些差异显式进入结果。
Static admission 要求预定完整路线可完成；不足时也在任何 Linear 调用前拒绝。

在已消耗 c、下一次 actor 成本 a 的状态，STOP 先支付 a。选择 refiner m 必须同时容纳
`c+a+cost(m)` 以及之后尚须作出的 actor 决策 a；只有两种 refiner 都已经完成时才能免去第三次
actor，直接强制停止。因此一条 T 或 I 路线有两次 actor，不能删掉第二次 STOP 来伪造可行性。
真实执行只运行选中的 refiner，每条路线每种 refiner 至多一次。STOP 保持当前 token/image。

固定十四个整数预算：

`5791,5792,6080,7328,8992,9568,10720,11296,12064,13792,13920,14496,16992,18000`。

固定七个价格：`0,1e-6,2.5e-6,5e-6,1e-5,2.5e-5,1e-4`，主价格为 `5e-6`。
价格只重评分既有完整概率律的 `J=E[G]−λ E[MAC]`，不改变 actor、输出律或生成器。
激活、softmax、特征、RNG、验证、Python、I/O、FFI 和硬件延迟均不包含在 Linear MAC 中。
本实验不做加速声明，也不把离线完整枚举的实际开销记作某条推理路线的费用。

## 数据与隔离

只使用旧 bundle 的 train 1,078 条和 validation 359 条。它们均已用于此前开发或选择，
两者都不是本实验的新泛化验证。准备阶段核对训练/验证 ID 分离、原始输入/目标的 ID、形状和范围，
核对 raw/pre 的 train_ids 与 bundle train 相同，分离保存输入和目标。

`common.py freeze` 为 11 个本目录文件、9 个既有父目录文件、34 个旧资产记录完整 SHA256。
资产包括三个生成器、十八个低费 actor、原训练和选择 manifest、train/validation 数据和训练源码。
模型读取还核对 actor 文件与其训练 manifest、checkpoint、原训练数据 SHA、旧选择和源码的交叉绑定。

准备、源身份建立和评分可以读取旧目标；导出、资格及真实路径阶段不读取或哈希目标文件，
也不打开含 target 的原 train.npz。这些阶段只核对分离输入和源/模型身份，读取 prepare manifest
里的目标 SHA 字符串但不读取目标字节。validation 静态选择只通过下述冻结选择产物传递。
所有阶段前后复核适用于该阶段的身份；完整目标身份由准备/评分阶段负责。

## 精确概率律

每个 seed、split 分 64 行批次运行既有 B=18,000 的生成器 potential-state catalog。
这会离线计算潜在分支，**不是低预算下实际执行这些分支**。Catalog 只构造 θ 的条件律与载荷；
其控制特征第 92 位在新预算 actor 调用前明确替换，原 actor 还使用正确的 1,536 控制费用状态。

新 actor 只在正占用的状态计算：root 需初始文本概率为正；T 后状态还需 root 选择 T 且该细化文本
概率为正；I 后状态需 root 选择 I。零占用状态保存 int8 `−1`，不会调用 actor。
法定菜单使用真实 B 和下一次 STOP 责任。重新构造概率律时独立核对这些 sentinel、占用、合法动作，
并要求全部超预算叶概率严格为零。非法分支不能因“概率很小”被容许。

固定 320 个叶索引按 STOP 10、T 100、TI 100、I 10、IT 100 排列。
每个样本的概率和须在绝对 `2e-14` 内为 1，禁止负数或非有限值。
保存共享的连续 F64 payload/条件概率和各 budget/policy 的 int8 动作；不量化图像或概率。
所有 NPZ 成员按名字排序写入，避免容器顺序造成无意义的字节差异。
共有 69 个 catalog 批次，覆盖 4,311 个 seed×输入组合；这是固定执行计划，尚非实测通过声明。

完整评分使用既有 `terminal_rewards` 的联合目标：文字正确指标乘 `1−weighted_MSE`，
其中像素权重为 `1+3×clean_target`。同时保留准确率、weighted MSE、期望 MAC、五路线概率。
两个 split × 三 seeds × 十四预算 × 十二配置共 1,008 个单元；预定 732 个可完成、276 个不可完成。
不可完成单元标为 `no_complete_path`、数值为 null，不计作零成本、零质量输出或从表中删除。

## 资格门

只读取准备后 train 的前两个输入，模型固定，不读目标：

1. 对 B=0…18,000 的所有整数，两个 actor 成本、五条路线及五种 static 做 270,015 次完整路径
   admission/账本检查；这部分是整数实现核对，不是样本外模型实验。
2. 三个 seed 对所有十四预算、十二配置的可完成概率律检查合法性；B=18,000 的 36 个批次律
   与旧实现精确比较（每批两个输入）。旧原 actor 的 reference tree 明确按 1,536 构造状态费用。
3. B=18,000 共 72 条新路径逐字段对齐旧 single_path 的结果；仅统一 remaining 字段名并移除新增
   budget 字段，所有 payload、trace、RNG、layer shape 和 MAC 仍须相同。
4. 用仅依赖 used flags 的五条路线 fixture 和真实生成器，在每条路线精确费用及少 1 MAC 处检查
   dynamic/static 行为；拒绝不得发生任何 Linear 调用，tight-budget payload 必须对应 catalog。
5. `path_checks.py` 独立观察实际生成器 Linear 调用，核对每层 shape/矩阵尺寸、refiner 库存、
   actor 次数、完整费用、真实 RNG 抽样、每一步预算菜单和 STOP 保留的 image/token。

保留全部资格记录的 gzip 原件、来源身份、异常栈及布尔 passed。发生失败即 exit 1，正式导出拒绝继续。
两个导出入口均核对完整 qualification manifest、report、records gzip 的实际 SHA 与 prepared manifest
绑定，不仅接受一个孤立的 passed 字段。不把候选预算的资格结果当作已训练多预算模型的证据。

## 静态选择、真实单路径与分析

每个 seed、预算、价格仅在可完成的五个 static 内，以**既有 validation** 的均值 J 最大选择。
精确并列按 `STOP,T,TI,I,IT`。所有路线和全部动态策略仍完整报告；不只保留赢家。
验证集本身的比较为选择后的描述性诊断，不解释成无偏泛化结果。

真实路径阶段独立读取已冻结的 primary-price static 选择与 validation 输入。
只执行 `raw_confidence,pre_confidence,original,selected_static` 四个预定配置，全部十三个有任何
完整输出的预算和三个 seeds；B=5,791 四配置全部标拒绝。按固定 admission 合计 51,696 条实际路径。
其余 dynamic arm 的完整期望律仍已报告；它们没有本轮真实路径实测，不能扩大覆盖范围。

随机种子为 `SeedSequence([20261220,seed,input_id]).generate_state(1,uint64)[0]`。
不同预算和策略共享同一输入的种子；greedy actor 不消耗抽样。初始文字抽一次，使用 T 时再抽一次。
每条真实路径保留完整 image、token、route、费用、每层 shape/MAC、逐步 trace 和 RNG 信息。
相同路径必须对应已导出的正概率叶，token/MAC 精确相同，image 和叶概率绝对误差不超过 `1e-12`。
真实执行器没有 `.tree()` 或枚举调用；离线 catalog 仅在执行器之外用于核对已经发生的路径。

真实路径评分单独读取 validation 目标，报告一次抽样的 G、J、MAC 和路线计数及其相对完整律的差异。
51,696 条路径不会替换 320 叶期望值，也不是额外独立样本；跨策略同 seed RNG 的相关性保留。

分析输出每个 seed/split/B/λ 的动态－所选静态差，逐输入三 seed 均值，固定分位数和正/零/负数量；
另外列预算相邻变化、同一合法路线菜单内的行为变化、dynamic 拒绝但 static 可完成的预算。
价格部分严格为**同一 B 下固定候选均值直线的上包络**，记录交点、区间与七个固定价格结果。
它不是每状态可实现的全局最优控制；B 改变后的候选类也不自动嵌套或跨预算单调。

## 执行入口与保留物

本目录没有网络调用或后台调度。所有输出目录必须新建；任何既有路径导致失败。
真实执行由 root 发布之后启动，每个命令保留 stdout、stderr、exit 和前后来源身份。
下面的路径是本次实际已有资产，输出使用新的 `active_budget_run`，不覆盖旧研究。

```bash
BUDGET_SOURCE=/workspace/scratch/282018167c22/hepta-private-ci/research/ndu_completion_20261219/low_cost_control_20261220/active_budget_20261220
BUDGET_BUNDLE=/workspace/scratch/282018167c22/prior_digits/hepta-ndu-joint-20261220
BUDGET_RAW=/workspace/scratch/282018167c22/low_cost_run/training
BUDGET_PRE=/workspace/scratch/282018167c22/preconditioned_run/training
BUDGET_RUN=/workspace/scratch/282018167c22/active_budget_run
BUDGET_ARGS=(--bundle "$BUDGET_BUNDLE" --raw-training "$BUDGET_RAW" --pre-training "$BUDGET_PRE")

# 仅建立身份，须待审阅完成；发布 SOURCE_FREEZE.json 和全部源后才运行后续命令。
python "$BUDGET_SOURCE/common.py" freeze "${BUDGET_ARGS[@]}" --output "$BUDGET_SOURCE/SOURCE_FREEZE.json"
python "$BUDGET_SOURCE/run_laws.py" prepare "${BUDGET_ARGS[@]}" --output "$BUDGET_RUN/prepared"
python "$BUDGET_SOURCE/qualify_budget.py" "${BUDGET_ARGS[@]}" --prepared "$BUDGET_RUN/prepared" --output "$BUDGET_RUN/qualification"
python "$BUDGET_SOURCE/run_laws.py" export "${BUDGET_ARGS[@]}" --prepared "$BUDGET_RUN/prepared" --qualification "$BUDGET_RUN/qualification/report.json" --output "$BUDGET_RUN/law_export"
python "$BUDGET_SOURCE/score_laws.py" "${BUDGET_ARGS[@]}" --prepared "$BUDGET_RUN/prepared" --export "$BUDGET_RUN/law_export" --output "$BUDGET_RUN/law_scores"
python "$BUDGET_SOURCE/run_paths.py" export "${BUDGET_ARGS[@]}" --prepared "$BUDGET_RUN/prepared" --export "$BUDGET_RUN/law_export" --scores "$BUDGET_RUN/law_scores" --qualification "$BUDGET_RUN/qualification/report.json" --output "$BUDGET_RUN/path_export"
python "$BUDGET_SOURCE/run_paths.py" score "${BUDGET_ARGS[@]}" --prepared "$BUDGET_RUN/prepared" --scores "$BUDGET_RUN/law_scores" --paths "$BUDGET_RUN/path_export" --output "$BUDGET_RUN/path_scores"
python "$BUDGET_SOURCE/analyze.py" "${BUDGET_ARGS[@]}" --scores "$BUDGET_RUN/law_scores" --paths "$BUDGET_RUN/path_scores" --output "$BUDGET_RUN/analysis"
```

来源冻结与执行日志以外，各阶段 manifest 都记录文件实际 SHA、阶段、源码冻结 SHA、Python/NumPy
版本及平台。`analysis/summary.json`、`SUMMARY_ZH.md`、比较/预算变化/价格上包络 JSON 和
`primary_delta_J.npz` 给出结果；其他阶段的完整 NPZ、资格原件和真实路径 trace 仍须保存。
目录源码共 1,200 余行，建议按三组可审变更发布：预算核/单路径/独立账本；身份/导出/评分；
资格/真实路径 driver/分析。每组逻辑少于 500 行；全部 source 和最终 freeze 齐备前不得执行。
