# Hepta HCSN 全仓定位与研究前沿审计（2026-12-18）

## 结论与验收范围

**主线已具备 bounded neuron runtime、冻结特征权重编辑、连续时钟、研究型 HCSN 推理和训练产物绑定接口；最成熟的 12 月 14 日连续边界研究仍在独立分支。可微双通道、边界消息与 BP 的可行性已有实质代码及实验，但金融特定非线性优于匹配基线、通用无 BP 隐层训练、全模态基础模型及生产默认接入均未被证实。**

本次对主线所有 tracked blob 做内容读取、Git blob 身份和 SHA-256 校验、文件类型/行数/主题扫描；对下列核心实现和研究文档做定向语义审阅。**全文件内容扫描不等于 12,594 个文件逐行语义审计、全仓安全审计、全分支审计或完整 CI 通过。** 本次未重新训练历史实验，未运行全 Rust workspace suite，未读取或输出凭据内容，未改变主线 tracked 文件。

固定来源：[main 1c9bba2f4add855f5f47bde99d340bad3b7ab731](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1c9bba2f4add855f5f47bde99d340bad3b7ab731)，tree `2723bd3a1aeb6e654440d7e96e1e5e544c3a166d`。该提交为 PR #8605 的合并提交。GitHub connector 初始身份核验成功，后续触及 API rate limit；其后以已授权 Git HTTPS 固定提交读取补足，不声称已枚举全部 PR。

## 1. 实际覆盖及文件清单

| 覆盖项 | 实际结果 |
|---|---:|
| 主线 tracked files / 完成内容读取 | 12,594 / 12,594 |
| 总字节 | 176,161,139 |
| UTF-8 且不含 NUL 的文本文件 | 12,348 |
| 上述文本行数 | 3,479,691 |
| 二进制或非 UTF-8 文件 | 246 |
| 读取失败 / 缺失 / 内容与 Git blob 不符 | 0 / 0 / 0 |
| 远端 branch heads 清单 | 5,792 |
| 名称匹配 HCSN/neuron/rollover/spik/free-boundary/weight-edit/WSP 的 heads | 383 |
| 完整 tree inventory 的额外研究 heads | 3 |

`main_inventory.json` 保存每个路径、mode、type、Git blob SHA。`main_content_manifest.json` 保存每文件 bytes、SHA-256、读回 Git blob SHA、文本判定、行数与主题命中次数，不保存文件内容。`scan_main.py` 可重跑身份和主题扫描。远端分支数量仅是枚举结果；383 个相关名称不代表已语义审阅 383 条分支。

| 主线区域 | 文件数 | 含义 |
|---|---:|---|
| `codex-rs` | 10,375 | 主要运行时、协议、所有权及测试 |
| `qualification` | 689 | 有界资格证据、压缩历史记录及来源快照 |
| `tools` | 489 | 数值原型、历史研究与构建工具 |
| `docs` | 244 | 架构、计划、状态及接口说明 |
| `scripts` / `.github` | 190 / 159 | 检查脚本和 CI 定义 |
| `sdk` / `apps` | 118 / 93 | 客户端及应用 |
| `experiments` / `research` | 37 / 8 | 主线已有研究文件；不包含本轮未提交增量 |

主要扩展名：Rust 6,880、JSON 859、snapshot 751、TypeScript 714、Markdown 621、Python 532、TOML 272、SQL 241。文件数量不是测试成功数量。`codex-rs/hepta-neuron` 129 文件，其中路径含 test 的 53；`codex-rs/hepta-ndu` 60 文件，其中 22；`tools/hcsn` 364 文件。主线没有名为 `codex-rs/hepta-neuron-math` 的目录。

UTF-8 文本主题命中文件：NDU 263、hepta-neuron 182、HCSN 167、first-passage/first-hit/event 68、rollover 50、multimodal 46、weight-edit 21、He–Xiong 10、free-boundary 10、HIA 8、moving-boundary 2、Colab/Kaggle 1。正则命中用于定位，可能遗漏中文同义表达、缩写或无标签实现；压缩字节的偶然命中已单独隔离，不能据此推断功能存在或不存在。

根 `AGENTS.md` 已读取。主线另有 `codex-rs/tui/src/bottom_pane/AGENTS.md`，不在本次修改范围。研究模块不应借修改契约或调换参数来消除真实未闭合项。

## 2. 主线可接接口与真实边界

下表属于定向源码审阅，而非仅关键词匹配。路径均相对于固定 main。

| 位置 | 已有能力 | 接入新模型时的限制 |
|---|---|---|
| `codex-rs/hepta-neuron/src/continuous_time.rs` | epoch 绑定、整数微秒 clock、区间/批次规划、实际状态摘要提交和 checkpoint 恢复 | 是纯 planner；现有契约明确左端采样、区间内零阶保持 boundary。分段线性未来轨迹必须有显式新 profile，不能暗改 V1 意义 |
| `codex-rs/hepta-neuron/src/weight_edit.rs` | 冻结特征仿射头的 `A delta^T=R` 最小范数编译、两次重正交 QR、rank/residual gate、replace/preserve rows | 只保证所给约束行；不学习未观测隐藏表示，不证明分布外保持或任务收益，返回 candidate，不直接改 runtime |
| `codex-rs/hepta-neuron/src/hcsn_qvi.rs` | 研究型 CPU QVI、8 cells、166 参数、40 active bins、8 age bins、10 logits、二进制模型和 golden evidence | 固定模型/参数族；其 Call 与 risk 形状不能自动解释为新 He–Xiong 双债务合约 |
| `codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs` | 七个冻结流特征上的 ridge head，只读 qualification，绑定 artifact/contract/graph/checkpoint | legacy initial-active first risk 与 full-population risk 有显式 observation-law 区别；加载 head 不生成/训练新流，也不 adopt candidate |
| `codex-rs/hepta-neuron/src/multimodal_stem.rs` | 各模态有界 Q24 仿射投影、固定顺序拼接、缺失 mask、来源 digest | 这是输入接口，不等同于已训练的全模态 encoder 或 foundation model |
| `codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs` | worker 结果和 admitted job 的 lineage、模型、receipt、梯度覆盖绑定 | `prepare_hcsn_publication_v1` 仅接受 `TaskLossBackpropagation`，要求 optimizer_steps>0 与完整参数/细胞梯度；直接求解须增加真实学习规则和独立 receipt，不能用 NduCredit 标签绕过 |
| `codex-rs/hepta-automation/src/hcsn_job.rs` | 不变 job/output identity、start/status/cancel、实例身份及产物摘要 | supervisor receipt 证明身份/状态一致性，不证明导数正确、独立评估、GPU 使用或 NDU 增益 |
| `codex-rs/hepta-neuron/src/plasticity/{temporal_credit,real_time_credit}.rs` | 配对时间与 clock 明确的 Q24 eligibility/feedback 比较器 | 研究型 proposal，权重、效果、产物 adopt 另属 owner；信用分配与 task-loss BP 是不同算法 |
| `codex-rs/hepta-ndu` 及 `docs/modules/utility.ndu/STATUS.md` | 确定性 preference/recursive utility、条件协方差及回归积木、request-local 只读调用链 | 未建立生产 learned-FBSDE policy；NDU 适合做目标/预算/收益风险的控制与比较，不是免除梯度学习的定理 |

`docs/modules/neuron.runtime/TECHNICAL.md`、`docs/modules/utility.ndu/{STATUS,TECHNICAL}.md` 与源码一致地区分 source candidate、目标接口和 production activation。NDU scalar recursion 是有限 horizon 的后向效用递推；它不自动求得隐层网络的参数梯度。

历史 `tools/hcsn/continuous_task_r19_20261101/REPORT_ZH.md` 对 active-branch 切线有 156 条记录、1,919,112 scalar positions：branch 稳定组误差小，但保留 branch-switch 失败，后续细步长仍非全通过。不能把局部光滑分支的导数证据扩大为处处光滑。

## 3. 主线外的真实研究前沿

本次抓取并固定以下 refs；只增添独立 audit refs，没有 checkout、改 index 或推送。对应完整路径及相对主线文件差异分别在 `hcsn-*_paths.txt`、`hcsn-*_diff.txt`。

| 分支及 SHA | 定向深读发现 |
|---|---|
| `research/hcsn-boundary-flow-20261214-3a4a` / `b7b873caf3220b72061592590905df87ff617786` | 四状态因果 receiver、恢复/adaptation、margin transport、C1 饱和、ordinary BP、首发时刻 adjoint、Hopf/重复发放局部证据、域不变性、静态函数类逼近、instrumented stage identification、exact mechanism edit、移动边界误差界；一般吸引周期严格证明、真实新四状态多模态收益和完整联立随机风险仍开放 |
| `research/hcsn-hx-wire-20261214-7f46` / `f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1` | 真 HX equity/debt-loss 双 C1 条件、两层 boundary-only 网络、matching controls、真实小任务、同路径 moving-boundary 风险及 score gradients、Rust 全 BP、HIA 窄训练循环；主张范围明确受合约可行域和任务证据限制 |
| `research/hcsn-free-boundary-20261213` / `0640b7a9b7aa07a98cb56abc32f734222229cc51` | 区分静态特征、首达律、完整金融现金流；一般比值生成元闭合、共同负荷齐次性、联合隐函数 Jacobian；后续目录含稳定 first-passage/log 梯度和线性边界 deterministic-delay renewal |

31 个最初抓取文件的身份在 `frontier_sources/manifest.json`；额外移动边界文件身份在 `frontier_sources/moving_manifest.json` 和 `historical_moving_boundary_cases.json`。保存源文件用于复查，不据此宣称读取所有分支文件的全部内容。

### 3.1 两个解析通道确实能构造，但须说明新增条件

`f1d6bf2/research/hcsn_hx_wire_20261214/debt_put/README.md` 的同合约构造令 `F=P(tau<=m)`、`G=E[e^{-R tau}1(tau<=m)]`，`D=(p-c/R)e^{-Rm}`、`Q=alpha B/m-c/R`，默认债务损失 `L=D F-Q G`。额外要求 `L_x(0+)=0`，从而 `Q=q D`、`q=F_x(0+)/G_x(0+)`，得到 `Put=(F-qG)/(1-q)`，并与归一化 equity Call 双 C1 接触。

该 Put 是默认债务损失构造，不能未经证明改称同一个首达概率。正票息、回收率、边界及该额外接触条件的共同可行域受限：文档旧参数 `m=2,alpha=.6` 会得到负 coupon，不能当有效金融例子。默认后的神经恢复/重复发放也需要另设动力学；原金融模型终止于第一次默认。

### 3.2 移动边界并非从零开始

`f1d6bf2/research/hcsn_hx_wire_20261214/MOVING_ZH.md` 与 `moving.py` **已经实现**确定性分段线性边界的 killed-kernel Markov 递推、单调阶梯积分上下界、Brownian-bridge 独立验证以及全部边界节点的 likelihood-ratio 梯度。`b7b873` 已有路径速度包络、贴现首达与债务回收误差预算、联合生成元 residual 恒等式。`0640b7a` 的 `renewal/first_passage.py` 已有线性边界全部解析参数导数及带固定 refractory delay 的重复事件矩。

因此本轮值得补的具体工程子项是：**对固定确定性全路径，以高精度确定性 quadrature 产生可反传的 Torch 算子、包含贴现首达质量、正确参数链以及历史同路径对照。** 它继承既有方法，不宜再声称首次发现分段线性首达解或首次让边界可微。随机反馈边界与驱动共噪声时，固定已实现轨迹后套独立 Brownian 核一般改变条件分布；仍需联合状态模型。

## 4. 实验的实际结论

历史值来自固定分支已提交记录。本次独立重算 `runs.json` 100 条分类记录的 test bitmap、分母、模型/seed 键、epoch 数与均值，全部一致；结果在 `historical_record_recheck.json`。**这是记录一致性复核，不是重新运行训练或独立数据集复现。**

| 证据 | 报告结果 | 能支持 / 不能支持 |
|---|---|---|
| 首轮 Digits / AudioMNIST，5 seeds，30 epochs | HX 82.56% / 82.49%；宽 Transformer 87.00% / 85.61%；线性化 83.28% / 82.49% | 可训练；不支持金融非线性或同质量总体优势 |
| 第二轮真双债务两层，1,786 参数 | Audio 78.45%、Digits 77.96%；固定 boundary 降至约10%；same-wire leak 79.35% / 78.89% | boundary 路径确有用；没有分离出 HX 特有收益 |
| 264.5k 参数字符模型 | HX 2.56156 BPC，leak 2.52415 | 不能据此声称优于强 SSM/现代 attention |
| Flickr8k 2,999 train / 1,000 test | HX mR 2.928%、attention 3.382%、no-risk 3.480% | 小规模跨模态试验未显示 HX 领先 |
| 固定30epoch耗时 versus 首次 validation CE=.45 | HX/宽attention 1.394s/1.946s；达阈值 .813s/.329s | 训练轮数口径改变可反转速度排名，必须报告 time-to-quality |
| 同 HX 融合 GPU kernel | Colab T4 median 5.88× 对 step-PyTorch | 是工程加速，仍是完整 BP，不证明无 BP 学习或优于 Transformer |
| 直接求解 / weight editing | instrumented hidden paths + full rank 可精确恢复；窄任务 selective-pole/readout 有 fixed-budget 速度收益 | 内部状态监督/设计矩阵不是免费信息；仅普通语义标签时不识别，不能据此取代通用表示学习 |

各轮已复用过若干测试面板、做大量模型比较；旧探索性差值不能升级为新确认性显著性结论。小批次、长序列纯 kernel 比值不能代表同质量训练、真实任务吞吐、功耗或跨硬件胜率。

## 5. HIA 与 NDU 的可用位置

HIA 的前沿不只是一两个标量 primitive：`f1d6bf2/.../native_hia2/README.md` 已有两细胞、13 参数、256 step 的窄训练核心、17 scalar functions、整数/布尔 ABI、C++ 数组/循环和 host loss/selection。4,950 updates、9,000 predictions 与对应参考同类结果有记录；同运算 C++ 比 HIA 快（paired 比值约2.10与2.99）。定点整数程序的实际 staircase 不等于实数解析导数；全输入 no-overflow、compiler semantic proof、大规模网络/内存 ABI 和生产服务仍是独立问题。

HIA 最直接价值是固定算子编译、可复现精度策略、狭域 fuse、原生推理/导数和 provenance；它不提供“权重能无数据直接求出”的数学保证。NDU 可比较任务收益、风险、延迟、计算预算、遗忘成本以及候选 update 的 continuation value。两者服务于可验证计算与决策，不把失败的质量对比改成成功。

## 6. 仍需逐项验收的 blocker

| 子项 | 当前状态 / 下一证据 |
|---|---|
| 可微双通道与 ordinary BP | 条件性成立且有实现；保留可行域、稳定性、branch/contact 和完整边界参数链检查 |
| 确定性分段线性首达预测 | 理论和旧参考已有；本轮应补可训练确定性反传与旧数据回归，不重复包装已有结论 |
| 一般状态反馈/共噪声自由边界风险 | 开放；需要联合 law/生成元及现金流，不是换一条静态 boundary 即解决 |
| 真正隐藏表示的无 BP 训练 | 开放；普通标签不足以唯一恢复 instrumentation 下的内部目标。报告 rank、condition number、监督构造、预处理、求解和搜索总成本 |
| 金融结构的独有收益 | 开放且已有反证性消融；需 same-wire leak/tangent/no-risk、相同预算、未用过 holdout |
| 全模态 encoder / foundation model | 开放；现有小任务、Q24 stem、文本/图文小实验不够。需强同质量 baselines、规模趋势、训练/推理时间及内存 |
| HIA/GPU 工程优势 | 只能在明确实现/硬件/精度/任务口径内验收；已有窄 HIA 更慢记录必须保留 |
| 主线训练、产物、runtime integration | 接点存在但契约不一；研究成功不是默认启动/生产采纳。定义新 schema、numeric budget、lineage 后再做针对性接入 |

## 7. 本轮产物与独立复核入口

- `main_inventory.json`：所有主线文件 Git tree inventory。
- `main_content_manifest.json`：全内容校验和主题清单；零身份漂移。
- `historical_record_recheck.json`：100 条历史分类记录 bitmap 和汇总一致性复核。
- `historical_moving_boundary_cases.json`：旧 flat/rise/fall/cell0/cell1 的时间、边界、首达区间、Monte Carlo 值、节点梯度和同时置信半宽，附固定源提交与 blob SHA。数据抽取不算新实验。
- `frontier_sources/`：固定版本研究文件，支持复查数学和经验主张。

本报告供新实现独立审阅使用。任何后续新模块的正确性、数值结果、代码提交和远端推送应另附实际 source hash、运行记录与结果；不能沿用本报告的主线身份或历史实验 receipt。
