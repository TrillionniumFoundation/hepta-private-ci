# 一般冻结特征下的分动作充分统计量

本变更以 `cab48b6ef1749ee593e1807c2b63ccbb4ba7ddc6` 为固定源码基线，向原 `codex-hepta-neuron` 增加一个受限统计核，沿用现有 `HeadLearningContractV1`。四份 Rust 文件已完成一次限定原生资格：**10 项通过，391 项未选择**；随后 scoped fix 与 fmt 均成功。没有在 fix/fmt 后重跑测试。完整命令、原始结果身份、源哈希及边界见 [QUALIFICATION.json](QUALIFICATION.json)。

既有 `HeadStatisticsV1` 完整目标行、CellHead V1 编码，以及 `owner_terminal.rs` / `learned.rs` / `shared_terminal_bound_training.rs` 的 selected-action 常数终局均值能力均保留。本次新增一般冻结特征下的逐动作 Gram、RHS、完整 target energy 和计数，不增加 solver、第二套 owner 或训练服务。

## 数值合同与缺失反馈

每条输入沿用 encoder、feature schema、归一化、目标单位、目标函数、prior 声明、generation、动作 ID 和原有容量/Q24 范围。每行只声明一个被选动作；自动附加原合同的 bias 特征。

- `Missing` 保留事件 ID，消耗 MAX_ROWS、增加 selected_count；不增加 observed_count，也不贡献 G、b、c。
- `Observed { value_q24: 0 }` 是实际零反馈，贡献 G 和 observed_count。
- 未知动作查询返回 None；已知且没有 observed outcome 的动作返回 `UnlearnedNoObservedOutcomes`。
- `ObservationsAvailable` 只表示存在数值观测，不代表覆盖充分、拟合完成或可采用。
- 空统计是本新增类型的合并单位元，旧 dense V1 的空行规则不变。

对每个动作 a，统计保存 G_a=Σh hᵀ、b_a=Σh y、c_a=Σy²，以及 selected_count 和 observed_count；数值和均只遍历该动作有 observed outcome 的行。目标能量 c_a 使绝对平方误差可由 wᵀG_aw−2wᵀb_a+c_a 完整重建。Q24 范围和 65536 行上限使每个未正则化 G/b/c 项的绝对累加界不超过 2^70，使用 i128。

不相交分片合并同时移动并累加每个动作的全部 G/b/c/count。显式置换只允许动作顺序变化，其他合同字段必须相同。重复事件跨动作、跨分片及 Missing 后重交 Observed 都拒绝；该接口不是 delayed-outcome 修补入口。失败返回错误，不改变任一输入。

所有统计是未正则化的原始和。核不添加先验；prior digest 只检查声明一致，不能代替实际先验矩阵绑定。最终 solver 应只加一次全局先验。晚到结果或纠错需要原 owner 的明确终态冻结、重新冻结或替换合同；数据撤销需保存原贡献，不能从合并摘要重建丢弃的明细。

## 已执行的五项新增控制

1. 100 条明确合成数据：90 条选 A、值 1；10 条选 B、值 2。显式特征为 0，附加 bias 给出 h=1。λ=1 时正确逐动作 ridge 比值为 A=90/91、B=20/11；错误把未选反馈填零并使用共享 Gram 得 A=90/101、B=20/101。此反例针对缺失反馈填零的误用，完整 one-hot 分类目标本身是合法监督任务。
2. 两个显式特征加 bias，三分片与集中统计相等；动作置换、结合次序同步核对 G/b/c/count。统计复算的完整平方误差等于逐行残差，并核对先验仅加入一次。
3. Missing、实际零、未知动作、已知未观察动作和空合并单位元可以区分。
4. 重复事件、Missing→Observed 重放、错误动作置换，以及单位/prior/generation 合同差异均拒绝，输入保持原样。
5. 非法行与 Missing 事件容量上限拒绝；Missing 不能绕过去重或容量限制。

同时运行五项原 head learning contract 控制，覆盖原编码/摘要、合同语义绑定、动作身份、范围和去重。它们与新增五项合计 10 项；没有将其称作整个 neuron crate 回归。

## 原生资格与发布字节

P4 独立源码树固定于上述 cab 基线，使用已安装 Rust 1.96、原 nextest 和同仓 just 工作流；单次 job `1a2cdbbcfde-13a23-58fa`，nextest run `eee368fe-b17e-48f7-84a5-47d69cf6798a`。

```text
just test -p codex-hepta-neuron --lib --offline --locked --test-threads=1 -E "test(head_learning_contract)"
just fix -p codex-hepta-neuron --lib --offline --locked
just fmt
```

测试命令耗时 19.003281956 秒，10 个测试体合计 0.237 秒；fix 为 18.006152514 秒，fmt 为 1.000865402 秒，三步 exit code 均为 0。MemoryMax 为 4 GiB、CPUQuota 为一个 CPU；全组 memory peak 976420864 字节，max/oom/oom_kill 均为 0。入场等待 0.057529393 秒，无重试。

测试期间四份候选字节不变。Clippy 仅把新增测试末次使用的 `..base.clone()` 改为 `..base`；生产逻辑未改。fmt 改三份文件的布局和导出顺序；两份完整差分已逐项审阅。遵循仓库工作流，fix/fmt 后未重跑；发布字节由 FINAL_SOURCE_MANIFEST.json 单独固定，不能把它描述成再次受测。

原件包：`MASKED_KERNEL_NATIVE_ORIGINALS.zip`，145987 字节、64 个文件，SHA256 `27ddc67f5fd572af96617380727c21d4c39ee46b9f059c6ce8cc0e0716f3a80b`。保存位置和原结果/差分哈希均列入 QUALIFICATION.json。

## 统计解释和剩余接线

合并恒等式是确定性的，不需要样本独立；泛化或条件价值解释另需假设。当前核精确描述 observed 子集。若要把其解释为所有 selected 事件的条件价值，仅写 E[ε|h,a]=0 不够：还需 outcome-observation 的适当可忽略性/MAR，或直接在 observed 条件下满足 E[ε|h,a,O=1]=0，并具有相应覆盖；否则 Missing 机制可依赖结果而产生选择偏差。

本切片没有奖励真实性证明、反事实反馈、逆倾向无偏性、生产 owner 接线、新 solver、模型训练或采用，也未读取新官方 test。后续应复用原 owner 形成冻结终态行和现有参数/采用合同；本统计核的通过不关闭这些独立资格。
