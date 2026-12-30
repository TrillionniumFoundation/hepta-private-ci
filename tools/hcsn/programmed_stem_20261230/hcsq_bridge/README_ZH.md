# HCSQ0001 读写、提案冻结与数值消费

本目录在 [主干 025e3b3f](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d/codex-rs) 的离线切片里实际编译并运行了输入编解码、Reader 绑定、请求及运行时摘要、Cell 提案冻结、V3 数值头和稀疏状态转移。两批共 36 个手工构造的输入逐字节读回，独立 Python 实现核对了 252 个 Q24 标量以及各个观察摘要。所有样本均为实验身份，`DENY_ALL`，授权调度、签发及外部动作次数均为零。

## 复现

在本目录运行，`UPSTREAM` 指向上述提交的检出根目录。只读 `SOURCES.json` 所列 20 个上游文件。每个文件同时核验 Git blob 与 SHA-256。需要 Linux x86-64、NumPy、可离线使用的 Rust 工具链和 Cargo 缓存。实测 NumPy 1.26.4、rustc 1.95.0、sha2 0.10.9、serde 1.0.230、serde_json 1.0.157。源码、权重、帧和二进制都在临时目录内组装，结束即移除。需保留相邻的 `closed_consumer`、`organ_bridge`、`hia_feedback`、原笔迹与光学编码器等文件。第二条命令另需 `../knowledge_hia/EXAMPLES.json`。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
set -o pipefail
python3 -B run.py "$UPSTREAM" | diff -u RESULTS.json -
python3 -B examples.py "$UPSTREAM" | diff -u HIA_REPLAY.json -
```

这两条复现命令均重新编译。不同依赖版本可能改变 Cargo 锁文件和版本字段，浮点后端还可能改变量化前误差。数值比较及字节比较在脚本中强制执行。各进程使用刚编译的独立可执行文件摘要启动原 `bootstrap`，错误摘要被拒。该摘要来自本地实验进程，未声称有独立可信的部署选择。依赖当前可执行映像或实际时刻的摘要仅用于同次验证。

## 两组实测

| 来源 | 形状 | 份数 | 单帧字节 | 读回结果 |
|---|---:|---:|---:|---|
| 作者笔迹，经 paired | 1×192 | 15 | 1,601 | 全部一致 |
| 笔迹双行、逆序、掩码 | 2×192 | 3 | 3,150 | 全部一致 |
| 作者笔迹栅格，经 clock | 1×384 | 15 | 3,137 | 全部一致 |
| 独立 HIA 导出笔迹、栅格、语音 | 8×48 | 3 | 3,228 | 全部一致 |

第一批的 192、384 两组各取 0 至 6 的七个作者原型、同类另一变体和一个全零探针。原笔迹 `pen_cell.encode` 及光学 `transfer.embed` 均调用 `stem.recurrent`，使用 f64 与 θ。光学仅按 AST 取出原 `unit`、`embed` 两个函数，避开无关的 SciPy 图求解依赖。量化前检查有限和范围，最近偶数舍入，最大绝对误差分别为 2.9799×10⁻⁸ 和 2.9789×10⁻⁸，均不超过 2⁻²⁵。

按每个首原型的单位向量直接填写一个头的 query、key、value、local 四组系数，偏置为零。每组七个头独立模板参数为 7d，四组共享数值。单行自相似权重必为正，归一后分数退化为量化内积。两组原型各 7/7 命中自身槽位，笔迹变体只命中 4/7，栅格变体 6/7。样本极少，光学栅格化还用作者类别选择宽度，不能据此估计未见识别准确率。双行笔迹倒序只改变第 5 个头，分数从 32,474,018 变为 33,329,760，三个双向头均不变，第一名也没变。遮去第二行后七项分数完全恢复到首行。

第二批直接读入已锁定的三份 HIA 张量，保留原序、模态、掩码、坐标与全部 384 个有符号整数。按原导出对大端 i64 序列重新求 SHA-256，未用 digit、leader 或 scores_q48 做输入。导出明确未提供合法主机序列身份，脚本使用生成器、参数指纹、驱动和张量摘要构造实验绑定。七个独立探针使用固定 48 维 Walsh 符号行，系数为 ±1/8，不需要标签。四个因果、三个双向头每例共计算 4×36+3×64=336 对。笔迹、栅格、语音分别落到第 2、5、7 个数值槽。槽位仅供接口测试，不能解释成数字预测、日历或天气语义。向这批样本首次扩展时，Python 观察摘要仍用短序列的预算 28，比较失败。改为与 Rust 一致的 max(28,7n²) 后重跑，原 33 例结果文件保持一致。

## 实际调用和拒绝

1. [输入编码器原文件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d/codex-rs/hepta-infer-worker-host/src/cell_sequence_input_v1.rs) 完整编译。先构造 V3 不可变对象，再用原 `observation_bytes` 写文件、重新读文件并经 `CellInputEncoderV1::encode` 还原。帧为大端，52 字节头包括标记、身份摘要、到期时刻、行宽，之后每值 8 字节、每行掩码与坐标共 13 字节。Python 另行组装全部帧并复算身份、内容、向量、权重和观察摘要。
2. 每个字节的最低位逐个翻转，第一批 80,520 次、第二批 9,684 次均拒绝。这只覆盖每字节的一个位。另测截断、尾随、超长、来源、编码器、掩码、坐标、范围、过期、预算和重复头。三份 HIA 数据的六种有向错配，分别用外来帧、保留正确头部但移入外来载荷、外来数值头、外来提供器头，四类各 6/6 被拒。V3 允许构造 2×384，但原提供器的 512 项总上限拒绝全部 15 次。1×384 和 8×48 虽然元素总数相同，头宽、坐标与线格式均不同。输出轴另受 5 至 256 限制。
3. [原 Reader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d/codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs) 的 `bind`、`validate_request`、`freeze_cell_plan` 及 V2 冻结方法逐段原样提取。每例重复冻结摘要一致。超过来源期限、零期限、错误请求号、空 scope、空 NDU 都拒绝。改变非零期限、worker、reservation、scope、NDU 或操作摘要会得到不同提案。历史提案可重建。编解码器单独接受更换请求 principal 的重放，`validate_request` 也接受换成另一非零操作摘要。这两个局部函数不能证明授权或操作归属。
4. 已解码向量交给原 `SharedEncoderOwnerV1` 的一次恒等传递，七个订阅者获同一只读切片，未登记者被拒。重新组装 V3 后与原对象相等，再由[原 Q24 计算核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d/codex-rs/hepta-infer-worker-host/src/model_worker_sequence_v3.rs) 读七个本地 JSON 权重头执行。独立 Python 整数实现核对点积、最近偶数舍入、相对距离、截断、饱和及摘要。七头批量数值调用与主机标量轴配置分开。原标量轴模型只能把单个数写到一个位置。实验把首标量置于第 0 位，零预测，用原 `sparse_tick` 测本地递推、同前驱重算、序号重放和时钟停滞。内核要求校准，未发布任何检查点。
5. 七分量经独立 `HCF1` 打包，沿用 `closed_consumer.run.stage/consume` 与 `organ_bridge` 锁定的七个原模块及 HIA 路由表。每次构建实际调用 mass 与 gate 各 448 次。正常回放 33+3 条，共生成 180 个本地类型记录，独立复算、暂停及恢复均一致。冲突提案另跑 36 条并全部拒绝。HCF1 仅对下游七分量和提案进行复核，未把 HCSQ 原始帧、Cell 计划或授权嵌入其记录。该程序可检查离线接口连续性，不具备端到端主机证明能力。

## 仍缺的四层主机条件

| 层次 | 仍需完成 |
|---|---|
| 来源与待处理操作 | 真实来源、租约、主体、Cell 作用域、NDU、原始操作身份，真实 `CellPreparedDispatchV1` 与 `validate_prepared`，普通请求的 Assigned 所有者以及持久化 pending。 |
| 授权与调度 | [异步主机](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d/codex-rs/hepta-infer-worker-host/src/sequence_reader_host_v2.rs) 需要有效分派、资源测量、持久尝试记录、签名 FinalUse、撤销检查及重建核对。当前实验没有签名、授权器调用或 worker 派发。 |
| 双时钟与真实执行 | V3 缓存和数值核验证了历史边界 t=1/2，也实读系统 Unix 毫秒，拒绝历史数据，并在自设 120 秒短窗口内得出同分。稀疏递推的微秒序号为合成值。仍缺原 Cell 时钟纪元、授权后计算前的队列采样、资源和写入故障证据。 |
| 读回与提交 | [Cell 调度桥](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs) 与[受控执行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d/codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs) 要求原控制器与 worker 日志事实、读回、恢复、决定、见证和提交。未调用这些路径，未生成主机推理回执。 |

编译边界可在 `build.py` 逐项核查。输入、V3 特征、数值计算核、权重加载、运行时引导和共享编码器使用完整文件。必要的绑定、冻结及数据类型只取锁定源码对应区段。CellKernelV1 只保留关联检查点类型，未使用的控制错误载荷用不可实例化类型。稀疏模块移除了未使用的分裂接口与相关依赖。这里未构建完整工作区，也未验证跨进程持久授权。
