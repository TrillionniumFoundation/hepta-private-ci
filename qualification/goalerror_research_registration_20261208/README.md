# 原已训练 GoalError readout：研究登记、冷读取及撤回拒绝

本补丁把 #8213 的来源绑定研究模型接到现有 `LearningArtifactOwnerService`，完成固定原字节的发布、独立选择验证、当前登记重验、第二进程冷读取以及训练数据撤回后的拒绝。模型保持 `ResearchCandidateOnly`，发布及选择回执保持 `DENY_ALL`。这是实际原生模块之间的研究接口验证，未接普通 daemon 默认策略，也未增加独立任务样本或 RSI 收益证据。

基底为 #8213 的 `113a07f8fa95b9136e0580c6a0ce69757071a65c`。artifact owner 全部 51 个源文件及 Cargo manifest 均按 GitHub blob 核对到 `bd2442cc15755eb5c79178181706693a638e3a9d`；验证使用完整原 `hepta-types`、`hepta-learning-artifacts` 及实际 Agentd 数值/Observation 模块，没有复写模型公式或 owner 类型。它是隔离原生验证，不是完整 Agentd 或全仓 CI。

## 接口与不变量

`FrozenObservedGoalErrorArtifactV1` 导入一个已固定 SHA 的原 readout。版本化二进制 payload 保存整个原 checkpoint 原字节、明确 readout ID 和原始 f64le 参数；长度有界，冷解码拒绝额外尾字节、变化的参数或原件。V2 manifest 从这些原件生成目标、schema、归一化、原 checkpoint/readout、模型、参数、source plan 和声明的训练数据身份。host 提供 producer、runtime/device profile 和有效期，产品模块只交给已有 owner 验签与提交，不创建签名人。

`RegisteredObservedGoalErrorResearchV1` 通过独立 selector 和实际 CURRENT 加载。每次数值调用都重新检查 owner trust、完整 manifest、有时效的 CURRENT、selection，以及 owner 当时安装的 withdrawal frontier。V2 的 compatibility registry `support_digest` 绑定整个 V2 manifest digest，不能将它误当训练数据 digest。

关键回归边界来自原 owner 的真实实现：`install_withdrawal_frontier` 不改变 compatibility registry 的 CURRENT。因此只检查 CURRENT 的缓存不足以发现数据撤回。新 reader 每次额外调用现有 `withdrawal_registry().admit_manifest(...)`；任何检查或来源绑定失败都会关闭 reader，不能退回旧缓存继续读。

## 实际执行及首轮失败

原生工具链为 Rust/Cargo 1.96.0、cargo-nextest 0.9.152、just 1.58.0，HeptaRuntime 的 Rog Linux 自有目录。新增 3 个 import/manifest/payload 测试经真实 `just test` 通过，14 个旧测试按固定过滤器跳过，零 retry。只复用一个历史真实 Observation 的 `program.left` 和一个原已训练 readout，不调用 encoder、fit 或任务执行。

首份冻结 `PLAN.v1.json` 错写了短名称 `left`。原始请求实际标识为 `program.left`，源码在 candidate lookup 处拒绝，尚未进行新的 GoalError 数值计算。该轮实际 owner fixture 已完成发布，不能抹掉这项效果或准备成本。完整错误日志、初始计划、已提交的 fixture store、源包和 ELF 均保留。

`PLAN.v2.json` 显式修订这个 ID，保留同一个原候选、模型、数据、预期 bits、门槛和总数值预算。复用同一 ELF `38420558ac8ad2e912b3d4fd133cc0e2b372520916d17bb152b9de63690c471f`，没有重新编译或重复 3 个测试。新自有 fixture store 中一次 live 和一次独立进程 cold 读取均成功：

| 核验项 | 实际结果 |
| --- | --- |
| 原完整输入 | 1024 个原有符号 FP32 值；tensor SHA `2625e49efd4602c7bfef51571075e4c06ccce316a926be94a5184fcec8af6d9c` |
| 原模型及参数 | live/cold 模型 digest 和 3,073 个 f64 参数原字节相同 |
| GoalError 数值 | 两次 bits 均为 `3fea8fd77acf4f32`，raw score 为 `0.830058803427596`，Q24 为 `13926076` |
| 错误 target/schema/dataset/payload | 在发布前拒绝，原 registry 未改变 |
| 错误选择、过期 CURRENT | 分别返回 `ManifestMismatch`、`Host(CurrentHeadExpired)` |
| 数据撤回 | CURRENT head 仍为 `e9ba136c943b96cde7bcb90021b34a285d4ba47de606562d005af02df6b98198`，却返回 `WithdrawnDataset` |
| 失败后再读 | 返回 `research artifact reader is closed` |
| 旧证据文件 | 32 个文件在前后 SHA 映射完全相同 |

本轮完整数值预算只有两次历史 pair 的 readout；不是两条独立科学样本。第一轮失败没有新增 readout、encoder forward 或训练；第二轮也没有 encoder forward 或训练。读取次数依据已审调用图、两个独立命令的实际输出和错误发生位置核对，结果文件中的固定计数字段不充当独立测量器。两份 owner store 都使用清楚标识的 fixture 签名材料，不能据此声称已获得部署授权。

## 成本、格式与原件

首轮 wrapper 用时 25.795328 秒，其中 release build 14.226807 秒、`just test` 命令 11.177219 秒、失败的 live 命令 0.248162 秒。修订后 wrapper 为 0.140210 秒，其中 live 命令 0.092399 秒、cold 命令 0.037668 秒。这些是嵌套时钟范围，不能相加成两倍成本；CPU 原始测量另见 `COSTS.json`。

完成行为验证后，实际 scoped `just fix`、原 `just fmt` 和 `just fmt --check` 均通过。fix 只清理隔离验证 wrapper 的两条 unused reexport，三个产品实现/测试文件没有 clippy 行为修改。最终差异为范围说明、参数注释和 rustfmt 排版；原已执行字节仍保存，没有在格式化后重复行为测试。格式器采用精确上游脚本和配置，在明确标识的 scoped Git fixture 中运行，该 fixture commit 不是完整上游仓库 commit。

`validation-originals.tar.gz` 保留首轮失败、两轮实际 owner store、原 ELF、完整 as-run source、Cargo.lock、测试/运行输出、两份冻结计划、格式检查输入及日志。`SOURCE_IDENTITY.json` 和 `SHA256SUMS` 固定发布源码与归档字节。归档作为完整无损证据使用现有 blob-size allowlist 的一个确切路径例外；该 checker 只匹配路径，SHA 由本清单另行约束，不修改全局 512000 字节阈值。

## 仍然开放的生产与科学边界

原训练数据身份来自 checkpoint 元数据；导入和签名 fixture 不验证原数据真实性或 custody。当前原 Memory/ledger source-use 权限没有被更新。host 时间、runtime/device facts 不是由本编码器测得的证书；selector trust 是加载时固定配置，更换时必须丢弃 reader 并重新加载。一次同步 owner borrow 不是分布式 final-use 栅栏，返回 feature 只是历史数值。

本轮冷读取发生在安装 withdrawal 之前，随后在该 cold 进程证明撤回拒绝；withdrawal 的认证与跨重启持久分发仍是原 host 的职责。生产注册资格、FinalUse issuer、普通任务 composer、独立 calibration、原生反馈后代 completion 的发布接口以及真正先预测后执行的 `p_before_dispatch`/Outcome 关系均未被这项修补替代。尤其不能将旧事后分数当成事前预测，也不能用 `drive = prediction = p` 制造零残差。具体源路径和各 owner 分界见 `PRODUCTION-SEAM.zh-CN.md`。
