# 发布增量：62b 主线审查与 CI 修复

本文件补充已发布的 `1601d5cf577c831acc2fba584b31420df6db7bee` 审计包。原发布清单和既有实验记录保持不变；本次逐字核验主线 `4e0379b3f92693ddd21eb90363f334ccbe3b2c02` 至 `62b3f0118ef7fbd921f901fb93d4c6ac2f5b3aeb` 的 36 个提交、178 个路径：176 新增、2 修改，固定树 29,855 项。178 个路径与原 121 项清单无交集。新主线只增加研究与工件证据，没有改写本轮 Worker、数值修复或 joint-v2 冻结输入。

## 全局 law 梯度的新进展

`research/ndu_portfolio_continuation_20261229/natural_inputs/global_law_gradient_v1` 完成了两个固定四原子等权分布的一阶分块梯度接线。每个模态先对整份 law 求一次 NDU cotangent，再按两个 B2 块重放并累积参数/输入梯度。保存原件记录 8 次模型 forward、2 次整律标量 forward、2 次整律标量 backward、4 次模型 backward、160 次标量迭代，以及 6 个实际拒绝。

这是原 `content_ndu_gradient_v1` 图像/语音模型的资格推进，不是 persistent-C 模型续训；没有 context head、optimizer 更新或 native 调用，也没有重跑原 B4 对照。四个固定样本及概率均冻结，不能外推总体无偏性或真实在线分布漂移。

若隐式全局目标满足 `F(U,Y,p)=0` 且 `F_U` 非零，一阶链式法则给出 `dU/dtheta = sum_i alpha_i dY_i/dtheta`，其中 `alpha_i=-F_Yi/F_U`。分块正确性要求先绑定完整 law 的 cotangent，在各块重放期间保持模型代际、原子顺序、概率及模型状态一致。对每个小块独立重算非线性 NDU 后取平均，一般不等于该整律导数；冻结 cotangent 的 surrogate 也不能直接用于二阶导数或可学习概率的完整导数。

本次复核只读原公开数值、源码和 manifest，没有加载私有 Tensor 或新增模型/反向调用。该接线为分布式局部学习提供可执行起点，但普通 Cell 的信用分配、采用与后继任务仍需集成。

## WSP：实际 checkpoint 的原生工件链完成

固定的 Linux stdio MCP 原件表明，预选的 9,988 字节 checkpoint 已完成一次旧字节负控、一次 768 元素原生 patch 和一次原生 restore。candidate 与先前冻结候选的全文件 SHA 一致，restore 的全部字节及 SHA 与原 child 一致；正常 EOF、exit 0。该具体工件缺口已闭合。

实际完整 binary 来自 Runtime `2d6af0fc259986e2a048c1fc783b800fe987805f`。两个相关源文件与后来的候选版本同源，只能支持该组件事实，不能继承新 binary 的完整 CI、FirstPassageMass guard 或完整 HIA 资格。原 Mac 平台拒绝包保留。工件仍声明 `behavior_evaluated=false`、`production_eligible=false`，没有生产激活或新质量评估。

Tokenizer 当前纯序列路径复演为 32/32，通过时没有 encoder forward；历史 GPU capture 未保存对应输入字节，不能用当前重建补造历史一致性。其 cgroup 峰值碰到 1 GiB 上限，不能据此批准完整 encoder。云三样本协议仍只是设计，runner、完整私有输入身份及实际资源资格未闭合。

新的 top-4 支持集仅由历史 parent head 耦合确定，为 `[454,467,298,456]`，旧 child 差分和固定 ACT 成本继续扣除。含交叉项的有限扰动配对界排除原 31/31 错行在该预算、该支持族中的修正；最小间隔/上界为 8.2005175475，最小剩余间隔 0.1359351691。范围是固定 capture 的理想实数模型、F64 求值，不是任意 F32 候选的全域数值证明，也没有新增候选或交易收益。

本次 WSP 审阅核验五份 manifest 所列 55 文件、406,280 字节，另对保存的 tokenizer 和可达性记录重新聚合。新增 tokenizer、模型、原生与 provider 执行均为零。

## 默认模块文档门：区分环境与历史资格

在干净的 `1601d5cf` 上，默认 `scripts/hepta-module-docs.py verify` 首先因浅克隆而无法确认五个历史 sourceBase 的祖先关系。采用服务器支持的标准 `git fetch --filter=tree:0 --deepen=1600` 补齐固定 main 的提交历史后，五项祖先命令全部返回 0；没有修改 `.git/shallow` 或校验逻辑。

完整默认门随后仍返回 1，明确报出 27 个模块的问题：8 个模块的映射源码已变化，19 个模块的映射路径在历史锚点不存在。这是实际资格记录陈旧，不能继续归因于浅克隆。原失败和历史补齐后的原观察均随附；没有把 sourceBase 直接重指当前 HEAD 来刷过门禁。

此前 `scripts/hepta-docs.py verify --profile development` 及 derived consistency 的通过记录仍有效于其原命令和范围，不能替代默认 qualification 门。`compiled-use` 的实际 owner 归属也仍待闭合。

## Windows checkout 修复与其他 CI 结果

`1601d5cf` 的 Windows Bazel clippy 在 `actions/checkout` 遇到已有长路径，Git exit 128，尚未执行 Bazel/clippy。仓库原 `core.longpaths=true` 设置位于 checkout 之后，因此无法修复这一步。

本次在 `.github/workflows/bazel.yml` 的四个 Windows 入口（shard、native main、clippy、release build）加入 checkout 前的 Windows-only 配置，检查 Git 退出码并读取 bool 值。补丁仅增加 40 行；移除四个新步骤后，整个 YAML 与原版完全相同，原矩阵、权限、目标和所有旧步骤保持。临时副本应用和 YAML 结构核验通过；没有宣称已在本地执行 PowerShell 或 Windows。

另两项失败具有独立原因：base-merge 身份门发现 event base `4e0379` 与运行时 main `d6cd52` 不同；Blob size policy 的 Fence 在 checkout 前无法验证本地 service-addon 的可执行文件身份，返回 `local_control_inventory_unavailable`，没有执行文件大小检查。不能将后者笼统归为网络故障，不能删掉 Fence 或放宽 allowlist 来消除。当前没有找到与该精确失败对应、已验证有效的版本修复。

该 head 的 Codespell 实际报告 236 处、83 个文件。与本轮 122 个路径相交的 8 处全部位于保留的首次 CI 日志摘录，活跃源码/文档没有命中；其余 228 处在本轮路径之外。保留这些历史原文，不修改原始失败记录来消除拼写检查；此门仍记作失败。

本次合入已审查的固定 `62b` 主线并提交 Windows 修复。新的 CI 必须按新 head 单独观察；推送不等于已合并、已安装或 CI 全部通过。完整原始失败仍保留在相应 GitHub job，随附 JSON 列出固定链接和官方配置依据。

## 仍未闭合的 RSI 主路径

七族接口及 Worker 修复已经推进，现有持久化和执行所有者应保留。下一步仍须实现普通 Agentd 的完整 Cell 安装、独立评价和后继采用；统一真实 HCSN 状态与生成元身份；完成 role/mixed/HCSN 迁移、路由切换及进程崩溃恢复；完成完整 HIA borrowed-loop 的独立验证。多代改进器的优势必须在新任务上，以冻结改进器对照、旧能力保持和完整资源成本独立证明。

本次补充没有新增训练、native 性能实验、生产采用或周期任务，也没有把上游已有科学运行计作本轮新增执行。
