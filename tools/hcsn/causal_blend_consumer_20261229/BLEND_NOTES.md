# 同代、同样本的双读出消费复核

这个离线实验只回答一个问题。三档 HCSN 在同一代基座上接入固定的四模式或 Jeffreys 一阶读出后，Hepta 的正式协调器、参数持有者和 Cell 能否按既有判据完成选择、下一次读取和回退。所有候选都固定为半权重混合，随后按调用者预先指定的告警规则投影。全程没有按仓、个例、面板或成绩选择专家。

## 证据与限制

- 历史复核沿用 `causal_risk_blend_20261229`，来源清单 SHA-256 为 `4ae8ed68ba8aeae977038e2a3e2f4bc3a0092dc44d37a0c6cb952f89804b9041`。两组各有 64 和 40 个工作流，预热分别为 4 和 8，评价点分别为 256 和 2,918。3,174 个历史目标反复用于 3 档、2 种专家和 FP32、Q24 两个编码，共有 38,088 对预报。没有新盲测标签。
- 每步专家只看已到达的位前缀。四模式按固定发射率、Q24 概率状态、四个归一化权重更新。Jeffreys 只计当前工作流的相邻转移。先在工作流内平均平方误差，再在每个仓库内对工作流等权，最后对仓库等权。短组告警是成功率严格小于 1/2，长组是失败率乘 6 大于或等于 1。两者分别按相邻可表示数守住原决定。逐条决定相同保证新增漏报和误报均为零，也意味着这一步没有减少原有漏报。
- 旧历史判据取自 `causal_history_20261229/causal_history.rs` 的 `Evidence::verdict`。须同时满足 Brier 严格下降、没有逐条新增漏报、总漏报不升。本实验对两个面板和两种编码取交集。另列 `causal_consumer_20261229/causal_consumer.rs` 四个合成点要求的平均改善严格大于 0.01 这一效应量对照，同样逐面板、逐编码检查。这是把原效应量用于等权历史均值的压力对照。生产选择策略没有变动。历史判据预期 6 个组合均满足，压力对照预期 6 个均保留原头，因为长组降幅均未达 0.01。实际 Rust 状态必须由测试日志确认。
- `frames.py` 从 `causal_stem_20261229/panel.json` 中按原顺序保留与两个评价面板都没有同工作流或同运行 ID 的前三个不同八位前缀，索引固定为 0、3、6。分别用于来源任务、下一次短成本任务、下一次长成本任务。它们只检验消费身份与跨步传递，不能把这些任务算作新效能证据。每档重新展开全部物理张量并核对 manifest，63 × 15 个 PRED 概率须与原 `panel.npz` 逐位相等。包内每档只保留三个前缀各 9 步的全部 28 路 FP32 分数、观察位、匿名摘要和评估序列。严格读包摘要为 `fa59b52f17577b4b2897b94e4225098905eaf977e4962501c54ec07e2d40c2b5`，长度 49,688 字节。
- Rust 进程重放固定的 28 路原始分数，核对 32 维输入与 8 维上一步传递，现场重新计算第二读出，仅替换第 8 号分数。下一步表示必须确实读到它，其余 27 路逐位保持。候选工件是方法字节和原头、模型、HIA 源、数据清单四个摘要构成的配方。它依赖此版本的解释代码。这里没有在 Rust 中重复运行全部稠密矩阵，也没有把配方当成可单独部署的完整权重。HIA 读出以旧原生配对摘要复核。主干 HIA 调用只在生成帧的 Python 路径发生。
- 复用真实 `CellParameterBundleOwnerV1`、`LearningIterationCoordinatorV1`、`propose_cell_update`、`enter_cell_step`、`infer_cell_with_clock`、`decide_cell`、`commit_cell_step`。选择后两个不同工作流都走 Cell。第一条提交给仅接受一次 NextUse 的协调器，另一条单独核对消费端回执。符合条件时用 Reset，拒绝 Preserve。回滚以新一代追加原头，旧头回执即使能重放也不能作为当前头。未达条件时走 NoUpdate 和 RetainedModelNextUse。
- 每个组合在同一个独立临时目录顺序启动四个子进程，分别停在评估、选择、读回和回退之后。父进程保存外部阶段摘要。新进程重算既有操作，逐字节对账原签名输入、头和摘要，再经 `from_snapshot` 检查阶段。这是确定性日志重建，尚未验证通用生产快照反序列化、掉电耐久性、多主机共识或独立第三方签名。健康度、资源、队列年龄、时钟及一步 Training 等为本地协议测试字段，不能用于性能或线上服务声明。每个 Cell 只能选择弃权，所有权限均为 DENY_ALL。

## 复现

公开数据和生成依赖位于 TrillionniumFoundation/hepta-private-ci 的 `3821c7e7b74e358258b5031372ce9d698cef06dd`。需要同级 `causal_stem_20261229`、`causal_history_20261229`、`causal_consumer_20261229`、`causal_risk_20261229`、`causal_guard_20261229` 和 `causal_risk_blend_20261229`。测试针对 `f49b329c` 的 codex-rs 基线。所有生成命令用空的实验副本，禁止覆盖原件。

用 Linux x86-64、GNU ld、NumPy 2.3.5 和 TrillionniumFoundation/Hepta 的 `11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc` 检出根目录作为 HEPTA_CHECKOUT。在新目录预置 `frames.py`、`packet.py`、`build.py`、`consumer.in`、`verify.py` 和可选的 `trace.py`。

```sh
export PYTHONPATH="$HEPTA_CHECKOUT"
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
python3 -B frames.py --new frames
python3 -B packet.py --create
python3 -B build.py --create
python3 -B verify.py
```

已有帧和包时可去掉两个 `--create` 仅校对生成结果。只验证已封装的证据时，`verify.py` 只依赖 Python 3.10 或更高版本标准库、`PACKET.json`、`blend_a.hex` 和 `blend_b.hex`。它独立计算相邻转移、四模式状态、FP32 和 Q24 配对摘要、逐条告警、精确有理均方损失、按 Rust 顺序累计的双精度值，以及下一次任务和回退的九点输出摘要。浮点 Brier 报表的复核误差须严格小于 1e-13，所有逐条配对摘要和告警必须相同。

在隔离的上游工作副本中将两份 hex 与生成的 `causal_blend_consumer.rs` 放入 `codex-rs/hepta-intelligence/tests/`，从 `codex-rs` 目录运行下列命令，保存完整标准输出和标准错误。请确保离线 Cargo 缓存和锁文件齐备。

```sh
cargo test --offline --locked --config 'profile.test.package.codex-hepta-intelligence.opt-level=3' -p codex-hepta-intelligence --test causal_blend_consumer blend_consumer -- --exact --test-threads=1 --nocapture >"$LOG" 2>&1
```

回到本实验目录，运行 `python3 -B verify.py --log "$LOG" --save VERIFIED.json`。常规日志只证明组合摘要与测试状态相符，`head_recomputed` 会标为 false。完整核对需先用 `python3 -B trace.py --create` 生成只增加打印语句的 `causal_blend_trace.rs`，在上游隔离目录安装这个独立测试文件，同一命令改用 `--test causal_blend_trace`，最终用 `verify.py --require-trace --log "$TRACE_LOG" --save TRACED.json`。该模式核对六份评估输入、原头和候选工件摘要、36 组九步读出、24 个阶段的包含关系及汇总 head。各阶段的 Cell 规范回执仍由 Rust API 生成，Python 只核对相应承诺的传递及组合。未提供日志时 execution 固定为空。
