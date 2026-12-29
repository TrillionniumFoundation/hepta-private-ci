# 固定 main 3b54ddc：完整路径重建与相关语义增量

## 完整路径库存已经重建

固定提交为 `3b54ddc8006f0d0efe031ea5117fd77bd54cb8c0`，Git commit GET 的 tree 为 `112be5c2851ba647f0f5c2b3c2b6ba6c6aec7f2a`。本次不移动任何 ref，也不将这个固定快照称为未来时点仍然最新。

新根保留 56 个直接项；23 个根目录中，20 个目录与旧 061c 保存 tree 完全相同。其余三个为新 `codex-rs`、`experiments`、`research`。research 的 171 个直接项中，仅替换 `cell_system_review_20261229` 和 `ndu_portfolio_continuation_20261229` 两棵完整子树，其他项按新父树逐项核同后复用旧递归原件。新的 research 合计 12,882 项。

| 完整固定 main 库存 | 数量 |
|---|---:|
| 全部路径 | 29,072 |
| blob | 25,447 |
| tree | 3,625 |
| gitlink | 0 |
| 声明的 blob 字节合计 | 456,906,740 |
| 相对旧库存新增 | 882（701 blob、181 tree） |
| 既有路径身份变化 | 28（12 blob、16 tree） |
| 删除路径 | 0 |

`RECONSTRUCT.py` 已实际进行纯 metadata 检查：全部响应要求 untruncated；对每个目录，以直接子项的 mode、名称和 SHA 重新构造 Git tree 对象并核完整 SHA；最终根也必须等于上述 commit tree。它不是只把响应里的 SHA 字符串相等当作完整性证明。`ALL_PATHS.jsonl` 是完整新路径 map，`RESEARCH_TREE.reconstructed.json` 是明确标记的重建结果；它们不是冒充服务端原响应。输入原件的完整 bytes/SHA 在 `INVENTORY.json.readset`。

## 九件旧证明源码仍准确适用于此固定快照

逐一在**新完整 map** 查找旧连续尺度证明所读九件 Rust 源，再重新核本地全文 Git blob 和 SHA256。九件全部同字，完整结果在 `NINE_PROOF_SOURCES_CURRENT_MAP.json`；没有使用“曾出现在旧库存”替代新路径身份比较。

这九件是 `moment_ndu`、其 enclosure/interval/range_v2，`stationary_ndu` 及 enclosure/policy_interval，`conditional_moments` 和 Agentd 的 `research_joint_portfolio`。这仅续接既有证明的源身份，不意味新导出的其他入口也已经全审，更不把 paid-cubic J 与 main moment-NDU 合成一个算子。

## 实际读到的相关新发展

本次完整读 2 件新 Rust 源与 5 件文稿，共 48,315 字节；每件均与新 map 的完整 blob 和大小核同，见 `READ_SCOPE.json`。以下区分源级事实与文稿所述外部实际，不冒称重新执行或独立重验其资格原档。

### 有限时域 interval planner 已有真实 Rust 入口

`codex-rs/hepta-bellman-operator/src/finite_moment_ndu.rs` 的 `solve_finite_moment_ndu_tsv_controlled_v1` 解析整图后反向求解。每个动作在后继最优区间两端调用既有 scalar point + enclosure；局部以最大下界选动作，再另传播该**完整所选策略**的区间，最终用最优上端减实际策略下端给 gap。`authority` 为 `DENY_ALL`。

`finite_moment_ndu_input.rs` 精确核整数 tick 对 binary64 域界、再向外转换；强制边进入紧邻下一层、有限层/节点/动作/输入字节上限，解析和数值共用 WorkControl。两文件所见实现与所读有限层归纳和完整策略区间论证一致，未见确定源级矛盾。

关键范围是**每个动作仅一个 count=1 后继**；方差真实为零，β 不带来风险分散效应。它解决给定有限确定图，未从自然历史证明商状态充分性，也不是任意共享参数网络的全局策略最优。README 报告 105 package tests、20 有效图、12 错误输入、264 Fraction 策略与 256 Decimal 策略；这些是本次读到的已发布记录，未在本任务下载全套资格输出或重跑。README 明确保留两个 near-tie 的真实非零策略损失，这是合理的 interval-policy 边界。

### 规划成本论证明确比较完整 paid 前缀

`completion_cost_bound_v2/THEORY_ZH.md` 的比较要求双方在同一个有限可行图、相同 setup 前缀，且部署完整策略真有 gap 上界 ε。若额外规划成本为 ΔcW、逆函数 Lipschitz 常数 C，则 `Jπ−Jb ≥ −C(ε+ΔcW)`；严格改善要求生成值差超过 ΔcW。正文还分别处理 generation/model 误差和完整值误差，未把相同 hash 当作共同图语义证明。

这与本线要求保留费用、Stop 和实际完整目标的原则一致，但其算子仍是自己的 moment profile。不能据生成阶段近最优或更高近似分数推断付费后的实际质量改善。

### 物理时间稿提出另一个有明确边界的候选

`physical_time_ndu_v1/THEORY_ZH.md` 明确层数不等于真实时钟，随机耗时需要联合核，费用位置及折扣/风险次序不能互换。其有限递归示例采用 `Φ(v)=E[v]−β Var(v)/2`，以及另行定义的精确 ODE 流；这些不是九件源码当前的 `βh(sqrt(1+var/h)−1)` 自动换元版本。稿件自己也保留不同 profile 和未执行状态。

它给出的固定总时长不同切分、平均耗时替代和风险/折扣不交换的反例，提示部署合同需冻结时钟与费用语义。该文没有把隐式离散步变成分割无关的连续真实控制，也没有补出普遍 reset 定理。

### 三模态 durable forward 是另一条已发布工程线

`natural_inputs/durable_real_forward_v1/README_ZH.md` 描述文字/图片/语音 HCSN 的事务已提交后退出、全新进程恢复，和逻辑 output-byte 的新收费口径；文稿报告真实资格与 301 项只读复核。这里**未**独立重验其模型、数据库或全部资格原件。它不等于本线 F3/四模态 paid DAG 已接入该 owner；文稿也明确 controller 联合提交、四模态及质量 NDU 训练仍需分别闭合。

## 尚未声称的范围

全路径清单及 tree 身份闭合不等于全仓逐行语义审计。新 cell 子树在本次完成的是完整身份重建，尚未全文审其生产改动；new finite planner 的 Rust tests 和外部 actual 也没有由本任务执行。全部 H、模型/native/codec、训练和 Git ref 变更为零。可复用的是明确同字的旧九核及本次实际读到的有限入口边界，不应把多个研究线的 PASS 合并为全目标完成。
