# Terminal attempt 自动配置接线：独立增量 V1
状态：仅源码候选，未 AST/编译/运行。叠加固定 f2db14d04e31a842105cc7ae7454cdf804333b4f 的 settlement 最终包 3f3fef351772b215780d3fe9b90eb655a94e7ec3，不覆盖原包。

## 1. 接到真实入口
原 AgentdConfig::with_shared_terminal_runtime 先核 bootstrap 的 agent/workspace/spawn identity、已配置 product intuition host 与同一 learning Arc、尚未附加第二 owner。全部原检查之后，新增自动存储 attachment，再保存原 bootstrap。
未配置 product host/learning owner 的默认进程仍不会凭空创建 ledger、签名者、Memory grant 或训练 authority；本增量不是把 absence 变成授权。
Unix 的既有合法配置调用无需另调 opt-in File API，即为新 TrainTerminalTableSettledV1/ReadTerminalAttemptV1 接通实际文件。原请求进入同一串行 owner、原 fit、最终 admission→settle→send。
旧 Train/TrainBound/TrainBoundObserved/TrainBoundProcessObservedV2/TrainTerminalTableV2 仍没有自动改成 settled 请求；不能将“文件已自动附加”写成“所有训练已结算”。调用方仍须选择明确的新 attempt 版本并保存 attempt ID。
非 Unix 自动配置原样返回旧 bootstrap，不创建目录或文件、不假称 durable 支持；显式 attachment 仍按旧实现拒绝。旧非 Unix 初始化不会因此新增失败。

## 2. 持久路径与恢复门
路径固定为已由原 AgentdConfig::load 核验、持有唯一 writer lock 的 agent_root/terminal-attempt-facts-v1/{journal,witness}，不读 caller 路径或环境覆盖。
已显式附加的可信 host 原 File 组合保持其原 scope，不再自动选择另一份文件。
Unix 检查 canonical agent/root；目录权限无 group/other 位，创建 mode 0700。打开目录和文件使用 NOFOLLOW；文件 mode 0600，打开后再查权限，原 store 继续核 regular、不同文件、single-link 与独占锁。
此处依赖原 host 对私有 agent 路径的保全及 writer lock；不声称抵抗有权同时替换 Fleet 与两个历史文件的对手。
已有目录只按 RecoverReadOnly 打开原两文件；没有 create/truncate/fallback。缺文件、空/坏 header、错误 scope/链/权限继续拒绝，保留原字节。
仅目录不存在且真实 Fleet 当前为 Starting generation 1、identity.spawn_generation 同为 1 时允许 create-new。原 Fleet 初态 Stopped=0，每次转换严格 +1；此条件排除已进入 Running 的历史代。
任意后代缺目录或首次创建中途只留下部分目录均不自动重新 bootstrap；后代报明确 history-missing，需要可信 host 另行审定迁移，不能把损失事实填成 not_started。
目录先 create-new，文件原 header/锁初始化成功后同步子目录，再同步新父目录项；任一步失败不删除已生成文件，不重试或补齐未知写入。
已有历史恢复保持只读；本阶段不自动旋转满容量 store，也不自动恢复训练。此保守策略会使没有历史文件的 Unix 既存部署在附加此新阶段时拒绝，需明确迁移。

## 3. 新必要回归，仍未执行
第一叶 native_config_attaches_durable_training_storage_without_an_extra_opt_in：走 Fixture 普通 with_shared_terminal_runtime，无显式 attempt File opt-in；复用原完整签名 sink→owner fit→publication/load 初始化，再执行真实成功、取消、InsufficientCellSamples 的新 attempt、读回和原文件恢复。
原显式 opt-in 新测试与旧 native 链保留；仅新增自动路径变体。恢复 helper 按该变体的固定 agent_root 路径读取，未另造训练 artifact。
第二叶 native_config_recovers_attempt_history_and_rejects_missing_history_after_running：普通配置生成原两文件；释放原 owner 锁；经同 config、同 learning Arc 自动重开；启动真实 owner 只读查询，核文件不变。
随后把测试独占目录整体改名保留，模拟 Running 后路径缺失；再次原配置 attachment 必须拒绝，且不重建目录、保留原 journal/witness 字节。不是生产删除或回滚操作。
上述两叶限 Unix。Linux 原 7 必需叶加新 2 叶共 9；Unix 非 Linux 不声称观测 Linux /proc 下的 fit 前缀。正常 whole-crate 工程门和 formatter 仍待 ROOT。
对未配置 product owner、非 Unix 和 legacy 训练请求的范围，不通过减少 Linux 必需叶隐藏产品差别。

## 4. 成本、权限及未闭合项
没有新线程、网络、模型、RNG、signer、permission issuer 或控制预算；未读媒体或运行科学。原 max_operations/deadline/cancel 与原 owner/source/generation 检查不变。
新增目录和文件初始化 I/O 不填为零；fit elapsed、reported-process-HWM、未知 CPU/allocator/结算 I/O 口径仍沿 settlement 合同，complete_cost_accounting=false。
恢复模式不返回 candidate；任何成功 proposal 的发布和使用仍须原当前权限/lineage 检查。新存储事实不批准执行或 NDU 改进。
自动配置只闭合新 settled 请求的正常文件组合。legacy 全迁移、历史部署迁移、store 轮换、崩溃后新写与完整资源收费仍明确未实现，不把本增量称完整 CellUpdate 或全训练 durable settlement。

## 5. 实读来源与修改规模
原 config.rs 0d1a54ed4e91bc44516d88575d116c12a193cfcf：129–222、474–502 及相关字段/构造；Fleet registry 0cfc1a98ee43af7513810a21ad3a9c50c40f9cd8：183–209、331–378；Fleet model 0f27a264473039867d32c83f387b6cd0cd2d0d74：133–189。
原 agent layout 30d3a88e199578ace3e2fb0387e86d0c467e3806：150–203；Agentd state 3f95e32841ce326f80be77dac9e0279d1602351b：614–624。沿用既有 Cargo75b207 的 rustix fs，不加依赖。
新模块 64 行；生产接线 7 行；其余为两实际 native 回归与路径参数。所有前像/逐字替换另列于 SOURCE_IDENTITIES/EXACT_DELTA；纯字节读回不等于 Rust 类型/平台或执行通过。
