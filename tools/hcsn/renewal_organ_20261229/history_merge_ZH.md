# HCSN 历史源码合并审计

**优先保留有因果对照的末态编辑、分角色读出与累计验收。** 末态编辑在只能读取最后一个向量时确实有用。首 23 层可被绕过，扩大骨干后三档预测也相同。现有证据支持一个可控的专用记忆与编辑模块，尚不足以从历史架构中选出普遍最优的通用基座。

## 源码覆盖

基线为 [b5b4cf1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b5b4cf1fe2305c1c620dc2a8c77754936e439fae)。[历史索引](history_inventory_ZH.md)收录 258 个冻结分支尖端中含 HCSN 路径、且内容不在基线任意路径下的 44,762 个不同 Git 对象。它不覆盖尖端之间已消失的提交。下表按内容去重。同一份源码被 100 个尖端引用仍只计一次。

| 独立对象 | 重核数量 | 证据边界 |
|---|---:|---|
| Python | 8,702，62,435,177 字节 | 七段不重不漏，重新验证 Git ID、逐段摘要、AST 与行级证据表汇总。8,700 个独立解析，2 个保留原始失败 |
| 系统语言与 HIA | 695，6,871,859 字节 | 重算原字节、扩展名、行数，核对[已有编译记录](SYSTEM_SOURCES_ZH.md)。117 个 HIA 对象含 54 个默认导出、60 个测试导出、3 个专门构建方式。未在此复编或运行 |
| 两份源码清单并集 | **9,397，69,307,036 字节** | 两份索引互不重叠。未逐行人工通读每个文件，未测试所有架构 |
| 两份清单外 | **35,365** | 包括回执与模型材料。此数是类别分母，后续独立复核的材料仍属于该类 |

[合并结果](history_merge.json)保留每段输入与内容摘要。Python 源码路径分布于 254 个尖端，选一个代表定位后只有 106 个尖端。独立复数得到 3,511 个类、52,282 个函数或异步函数、4,865 个 lambda、904,759 处调用表达式。分段名称匹配结果给出 91,238 处同文件调用及 48,545 条不同的局部边。合并器重新统计每个标签的命中量、校验关键边的定义与调用行。名称匹配不证明真实可达性，无法排除同名、动态分派与死代码。

| 可重叠语法命中 | 对象数 | 人工核对 |
|---|---:|---|
| 指定装配接口调用 | 87 | 71 个同文件还有原生库加载，45 个连宽松路径主题标记都没有 |
| 反传或 autograd.grad | 712 | 284 个同函数出现优化器 step，661 个无路径主题标记。仅说明代码里存在这些语法 |
| 参数保护标识符、编辑定义 | 950、46 | 其中 18 个同文件命中二者。22 个编辑定义所在文件另有数值求解调用 |
| 同类定义提案和采纳 | 4 | 2 个直接调用同类的两个方法，均属同一实现链，见[首批审计](history_python_ZH.md) |
| 分裂与分化同类定义 | 1 | 另一处名为 [differentiate 的函数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82/tools/hcsn/paired_renewal_20261225/active/selective.py#L146-L167)实际在比较自动微分与有限差分 |
| PFT 与 Theta 标识符 | 22、431 | 通用角度变量也能命中。不能从词频推断某种理论发挥作用 |

第 5,962 项 [worker.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/010069a9574a328c8358e9f1c72dca55289f9641/qualification/hcsn_training/worker.py#L30-L59) 中 propose 明确要求任务损失反向传播。第 2,977 项 [restart_context.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/112f915f670bee4b1bb50156531bdcd006b264ee/tools/hcsn/hx_strip_20261224/restart_context.py#L137-L197) 的 edit 做计数平滑并用验证集选偏移，同文件另有梯度更新。两者都不能直接计入纯知识手填证据。

**原始语法失败仍为两处。** 第 3,792 项是带缩进的 [descent.py 片段](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/math/optical_study/descent.py)。[已有重组记录](results/history_fragment.json)表明原构建方式能还原同提交中的第 3,848 项，合并时重新核对了其五个输入对象及产物摘要。第 5,608 项 [保留失败版](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b35dc241271a111c27b1a5fea72ad0112b43cd1a/experiments/hcsn_unknown_generator_r20_20261101/engineering_v2_bootstrap_syntax_failure/confirm_v2.py#L80-L86)第 85 行有一个多余右括号。只在内存删去一个字节后可解析。与同提交第 5,446 项 [对应实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b35dc241271a111c27b1a5fea72ad0112b43cd1a/experiments/hcsn_unknown_generator_r20_20261101/confirm_v2.py)相比，bootstrap、worker、passed 的语法树相同，run 与 main 不同。没有改动任何原始对象。

## 架构测量能说明什么

本节核对已有测量回执与逐项预测，未重跑实验或读取新标签。历史源码静态统计、上游报告、本轮项目测量分别记账。

- **历史构建与运行证据。** [稀疏闭包构建回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_continuation_20261229/knowledge_compiler/fused_v1/build_attempt2/build.json)的 Core 和目标文件摘要与已存专门构建记录相同，状态写明未运行。[动作与后备回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_rolehia_20261229/evidence.json)中三个 HIA 的源码和 Core 摘要均核对一致，回执所列实现摘要与批审目标生成器摘要不同，不能由此认定执行二进制相同。三档共享同一条 16 步输入，动作提案分量有变化，Decision 和 Router 两两比较均未变，实际有序后备结果为零。
- **当前图像读出。** [原数据](results/edit-0.1B.json)三档都从 1,082 升至 1,569 / 1,797，但与绕过骨干的空间读出逐项一致，去掉潜在特征反而是 1,572。[迁移集](results/transfer.json)的子体与空间读出同为 3,422 / 3,823，预测摘要一致，单用边缘为 3,428。应将可见增益主要归于直接写入的空间特征。
- **当前末态改写。** [回执](results/terminal.json)与[逐项预测](results/terminal_predictions.json)摘要相符。0.1B、0.5B、1B 的末态预测摘要均与同一组 700 条改写后输出相同。只看原末态及在两拍之间复位均为 341 条正确，且逐条一样。改写后为 639，绕过前 23 层与直接复用原符号也逐条一致。丢弃 ready 得 640，但完整恢复两段符号为 0，不能按单项分类分数删除该状态。
- **连续编辑。** [反馈保护实验](results/feedback_bound.json)的九批旧行退化由 128 降到 0，grow_pre 快照中 70 条保护规则使预测前后同批退化也为 0。但吸收反馈前在新批次相对初始模型仍有 99 次退化，593 次修复。与旧版的 515 次修复、67 次退化应分开读。旧版已冻结的[异源检测](results/transfer_clinc.json)在去重后分别为 85→84 / 90、405→403 / 498，[同源扩展](results/transfer_snips.json)为 12,437→12,482 / 12,997。脚本重算各类合计并核对预测封存摘要。这两个旧版迁移结果不能用于宣称 grow_pre 已经通过或未通过外部验证。

### 不查标签仍能证明末态改写存在退化

仅取七类任务已有的各臂正确数及预测相等关系。记 P、R、B、N 依次为改写后、复位、丢弃 boundary、丢弃 ready。用每个输出首次出现的位置表示相同预测，例如 0110 表示 P 与 N 相同，R 与 B 相同，且两组不同。700 行的五种模式为 0000 共 279、0110 共 323、0020 共 76、0120 共 21、0111 共 1。最后一行模式是 P 和 N 唯一分歧，N 比 P 恰好多对一次，故 R 与 B 在该行也必对。

| P 相对对照 | 预测不同行 | 正确数净增 | 修复行的可行范围 | 退化行的可行范围 |
|---|---:|---:|---:|---:|
| R | 345 | 298 | 299–321 | 1–23 |
| B | 421 | 356 | 360–388 | 4–32 |

计算方法是在每种模式内将行分配给不同赢家，也允许所有臂同时错误。枚举 0000、0020、0120 中 P 正确的行数，由总分固定 0110 中 P 正确数。尽量把 R、B 剩余的共同正确放在 0110，再把 B 单独正确优先放进 0020 仍有空位的行。前一步每增加一行共同正确，0120 所需位置只会减少或不变，后一步同理。因此剩余需求装得进 0120 当且仅当有相容分配。共 576 组可行退化数对。范围是相对于这些聚合约束的上下界，不能解释成实际逐条真值或置信区间。

## 下一轮证据优先级

1. 机器记录 18,137 个，按历史索引宽词表依次互斥分为设备、细胞或编辑 2,003 个，其余 PFT、Theta 或 HIA 340 个，其余模态 316 个，未标记 15,478 个。优先将同一次实验的版本、权重、输入、对照、逐项结果和执行状态连起来。未标记项也应保留，源码中的大量漏报已经说明原因。
2. 交叉核对 1,619 个张量容器、1,083 个模型线索、280 个校验对象和 1,186 个日志。重点核验非零有效参数和实际读取的权重、同一输入下去状态或廉价替代的结果、负例和历史故障。文件大小与参数总数都不能代替这类比较。
3. 4,067 个文档用来恢复协议与实验范围。7,601 个分片按同一归档集合重组后再算证据份数。其余包括表格与媒体 556、二进制 300、配置 252、文本 119、辅助源码 110、其他 54 和 Cython 1 个。上述计数按主类别划分，未按路径重复加总。

## 离线复算

先按[历史清单](history_inventory_ZH.md)恢复 QUEUE 与 INDEX_JSONL，CACHE 为按 Git ID 存放的原字节目录。除两份源码清单外还需上文两个机器回执对象。首批摘要放本目录，后六段为 results 中的 stage_*.json，可用 `--stages` 指向单独目录。关闭隔离模式、加载模型与启动编译器均无必要。

~~~sh
python3 -I -B history_merge.py "$QUEUE" "$CACHE" "$INDEX_JSONL" /tmp/review.json
cmp /tmp/review.json history_merge.json
~~~

[合并脚本](history_merge.py)使用 CPython 3.12.16。缺行、重叠、重复对象、Git 内容不符、分段见证表与汇总矛盾、独立结构计数不一致都会终止。精确复现要求相同的分段边界、解释器和结果文件字节。
