# HIA 图执行、四格改进器评价与当前源码复核

日期：2026-12-29（America/New_York）。固定审计基线为
`c39d5c4022d39977373ea16ccf35cc6c37a7f375`。发布前主线前进到
`db05b0042bb855189bcd4ff9ce9895172ac50535`；两者仅新增 14 个独立 NDU
研究文件，本次依赖的 Rust、脚本、文档、图源码及冻结数值核对象没有变化。
详见 [UPSTREAM_DRIFT_REVIEW.json](UPSTREAM_DRIFT_REVIEW.json)。
随后对这 14 个文件的数学与接线语义另作了
[NDU 增量审阅](../NDU_INCREMENT_REVIEW_ZH.md)，不回写初次路径比较的记录。

## 本次交付

1. [固定源码审计](../CURRENT_SOURCE_AUDIT_ZH.md)和
   [逐文件矩阵](../current_source_matrix.json)：当前泛型更新、typed checkpoint、
   七族、11 roles、17 个合法绑定和生产调用缺口的具体证据。
2. [神经科学与 RSI 设计](../NEUROSCIENCE_RSI_DESIGN_ZH.md)：公共干细胞状态、
   七族交互、三因子更新、稳态、可塑性保持和同父代四格实验。
3. [原生图消费者](../../../tools/hcsn/cell_graph_20261229/NATIVE_GRAPH.md)：
   冻结的 HIA shared ELF 真实计算每个更新坐标，Python 负责调度、历史和 FFI。
   完整独立参考轨迹和精确有理数界分别核对。
4. [四格消费者审阅](../IMPROVER_CONSUMER_REVIEW_ZH.md)：从固定提交
   `4c70ce172c273b4acd582653c9253a76ae28609f` 按原路径、原字节导入完整
   57 文件包，并增加当前身份校验和不覆盖的原子结果发布入口。

本增量没有修改原数值核、旧数学消费者、旧 freeze 或历史执行回执。
所有新增执行证据都保存在新目录中。

## 真实执行结果

| 检查 | 本轮结果 | 原始记录 |
| --- | --- | --- |
| 图目录受影响测试 | 45 项通过、0 失败 | [graph_suite.log](graph_suite.log) |
| 本地 HIA 图资格 | 32 组、13,440 transitions、53,760 returned native calls；完整轨迹相等、全部界通过 | [local_validation](local_validation/) |
| HeptaRuntime Colab 复现 | 8 项 native 定向测试通过；同 32 组图和 53,760 native calls 通过 | [colab_validation](colab_validation/) |
| 跨环境核对 | 全部 32 条解压后的完整轨迹逐字相同；12 个冻结输入逐项匹配当前源码 | [CROSS_ENVIRONMENT_REVIEW.json](CROSS_ENVIRONMENT_REVIEW.json) |
| 改进器入口集成 | 7 项通过；普通及 `-O` 的合法输出与旧 fixture 逐字相同 | [WRAPPER_ATOMIC_TEST_RESULT.json](../improver_consumer_review/WRAPPER_ATOMIC_TEST_RESULT.json) |
| 原数学包验证 | 原 `verify_evidence.py` 通过，57 个文件共 333,995 bytes 保持来源身份 | [PACKAGE_VERIFICATION.json](../improver_consumer_review/PACKAGE_VERIFICATION.json) |
| Development 文档门 | `PASS_HEPTA_DEVELOPMENT_DOCS_V8`，legacyPaths=0，unresolvedPathConflicts=0 | [development_gate.log](development_gate.log) |

本地为 Python 3.12.16 / glibc 2.41，Colab 为 Python 3.13.18 / glibc 2.39，
两者均为 Linux x86-64。Colab 请求为 `cell-rsi-native-1596-v1`，计算实际完成，
产物收集和摘要核验后运行资源已释放。云端 wrapper 冻结源码以 gzip 原字节归档保存于
[cloud_source.py.gz](cloud_source.py.gz)，解压后源码的 SHA256 为
`67320c9dfa5039bdcd8462107006561c1b5f39d0fc1ede0945a456a62fafe21c`。
原始结果归档为 417,631 bytes，SHA256 为
`4aa0780fdfe6b75ac32b38dbd23bb38be62a75fa2db4d9c76abfd8150c8f586d`。
仓库保存解包后的完整执行记录；[COLAB_RECEIPT.json](COLAB_RECEIPT.json)
保留任务身份、源码和产物摘要、资源上限及生命周期，省略账户和连接地址。

本地与 Colab 各自的 53,760 次调用是两次执行，不应与历史标量资格案例相加后
冒充独立训练样本。阶段时间包含不同工作，不能据此报告原生加速比。
外部模型、研究和发现成本未完整计量，相关字段保留 unknown。

## 图结果的数学范围

![32 组实际原生轨迹及有限时间界](figures/native_graph_bounds.png)

图中实线为四种子的逐时刻最大值，阴影为种子范围，虚线为对应有限时间界。
图只读取已冻结轨迹，没有新增 native 调用或训练；来源摘要保存在
[PLOT_SOURCES.json](figures/PLOT_SOURCES.json)。

这里执行的是七坐标比较系统。共同收缩因子为 `q=3/4`，归一扰动界为 `9`，
稳态包络半径为 `R=9/(1-q)=36`。异步公平窗口与最大延迟共同决定有限时间界：

\[
E_t\le R+q^{\lfloor t/(S+D)\rfloor}(E_0-R)_+.
\]

其中 `S` 为覆盖全部坐标的公平窗口，`D` 为有界延迟。
`36` 是渐近包络半径，不是宣称 420 步时每组误差都小于 36。
例如 delay=9 的 round-robin 四种子最终误差为 119、129、284、178，
均在该有限时间界内。输入边界、伪造整数除法 witness、源字节改变、
坏轨迹和饥饿调度均由相应测试覆盖。

这关闭了原先独立标量核到该异步图的数值消费缺口。
七个坐标尚不代表七种训练好的功能细胞；调度也尚未由 HIA 执行。
已有 scalar lowering 证明被原样引用，没有在本次重跑或扩展。
TemporalTrace V2 的 borrowed-buffer/循环独立 refinement 缺口仍然存在。

## 四格消费者的修复与保证

导入的原消费者负责 contrast、精确有理数范围、向外取整和
`alpha*w/[k*(k+1)]` 错误预算。新入口只补身份形状约束：
1–256 个 UTF-8 bytes、非空、无首尾空白，父代和改进器各两项。
它拒绝 null 父代、布尔 child 等类型，不把字符串视为身份真实性证明。

独立复核发现，最初版本直接写最终路径时，真实 `RLIMIT_FSIZE=128`
会留下 128-byte 截断 JSON。修复后先在同目录临时文件中写全、flush、fsync
并关闭，再用 `os.link` 不覆盖地发布。受限写失败实际产生 `EFBIG=27`，
最终路径不存在、临时目录为空；既有输出保持不变。独立审阅者另跑两项
相关回归，2/2 通过。保证是最终路径不会暴露部分写入的 JSON；不主张
目录 fsync 的掉电持久性，也不把完整发布后进程被终止解释成发布未发生。

该消费者仍是无状态研究工具，输出保留 `adoption_authority=false` 和
`rsi_established=false`。全局候选序号、真实冻结身份、独立样本、真实成本和
最终采用必须由既有 owner/ledger 与独立评价端接通。

## 审计范围与后续阻断

[REPOSITORY_SCOPE.json](REPOSITORY_SCOPE.json) 清点固定主线 27,033 个
Git entries、40 个 canonical modules 及一次完整远端 heads 快照的 6,312 个分支；
其中 385 个名字含 hia。它不代表逐行审完所有文件或所有分支。
当前语义审计取得 37 个核心文件完整内容，23 个完整审读、14 个定点审读，
并在完整 `codex-rs` 上检索生产调用位置。

旧 GOV-02 文档结论不能直接沿用：当前 classifier 已支持严格的 native terminal
receipt。最初本地失败来自 sparse checkout 缺少该 receipt、qualification 或
local action，补齐原 Git 文件后门检查通过；没有修改门规则或增加放行白名单。
先前 sparse 失败日志保留以便解释该过程。通过的是 development 文档门，
不是全部 runtime readiness，也不是生产实现的确认。

继续阻断完整 RSI 的主项是：实际 invocation provider、真实 typed learner、
生产 split/cutover ports、HCSN 与 durable Cell/普通请求的结合、借用缓冲区的
独立 HIA refinement，以及自主产生的新改进器在同父代、同数据、同总预算、
新鲜未来任务上的可重复净收益。源码审计和条件定理可分别缩小这些问题，
不能替代真实闭环实验。历史 391 项 Rust 测试等记录未重记为本轮执行；
本次未修改 Rust 源码，也未运行 Rust 测试。
