# 从普通任务回执到下一次迭代

[源码与测试清单](agentd_iteration.json) · [原入口审计](HOST.md) · [七类职责与发展方向](README.md)

**两个受控场景都完成了两次学习迭代。** 第一条路径先采用，再保持。第二条路径两次保持。系统能够拒绝分数更低或打平的复训结果。没有让模型自动发布，也没有把两次拟合同一个更新规则解释为递归改进。

## 从运行时进入

| 阶段 | 发生了什么 | 仍由外部宿主负责的内容 |
|---|---|---|
| [配置和任务宿主](../../codex-rs/hepta-agentd/src/runtime.rs) | [AgentdConfig](../../codex-rs/hepta-agentd/src/config.rs)可选择绑定一条容量为 1 的通道。每次只推进一个有独立日志的操作。磁盘工作放到阻塞线程池 | 须显式供给共享终态所有者、匹配信任、私有文件、独立见证和阶段适配器。默认命令行没有自动启用 |
| [来源](../../codex-rs/hepta-agentd/src/learning_source.rs) | 查询相同的历史结果和见证，核对序号、事件、链、已完成的进程代次、运行版本、来源任务、目标、信任、已观测的终态标签以及同一观察者的两项签名 | 仍须核准用途、权利、撤回、源数据关系、工具权限和外部模型版本。完成事件本身不等于有价值 |
| [阶段](../../codex-rs/hepta-agentd/src/learning_runtime.rs) | 宿主取得不可复制的驱动句柄，调用 bind 和 drive。运行时先持久预留，返回 Start 或 ReadBack。丢包、取消和无回执不会触发重复 Start | 每个适配器实际执行前核验权限和代次。回查不能重发。外部长期不确定时保留未决，不能靠超时推断成功 |
| [数据与拟合](../../codex-rs/hepta-agentd/src/learning_terminal.rs) | 校验阶段，冻结签名的数据集，明确纳入本次任务事件。原有 TrainBound 重新验证每条决策的生成方关系，拟合严格表格头。对序列化字节重新计算内容摘要，保留父代、生成代次、数据、更新规则与评价谱系 | 数据字节为签名快照描述符的大小，行数为引用记录数，拟合时间含队列和编码，向上取毫秒。完整样本驻留量、峰值内存和硬超时必须另计 |
| [验证和使用](../../codex-rs/hepta-agentd/tests/support/learning_fit.rs) | 测试宿主保留 B，严格胜出才进入提案。先固定选择，再从所选版本决定 C 的真实输入动作。结果写入选择、使用和状态交接记录 | 测试中的发布记录与选择文件均只在临时目录。未接生产发布、外部模型版本切换或外部真实用户 |
| [下一轮](../../codex-rs/hepta-agentd/tests/support/learning_continuation.rs) | 只允许已完成首轮的实际下一任务作为新输入。操作 ID 含前轮完整日志头，检查主体、作用域、目标、评价、所有者、模型和内容指纹，拒绝串换和再次绑定旧操作 | 旧日志保管、重启时选择最新可信见证和跨服务原子发布都仍依赖宿主 |

## 实际执行的四条回归

[拒绝与读回](../../codex-rs/hepta-agentd/tests/learning_runtime.rs)使用真实 Agentd、App Server、任务驱动和签名账本，模型响应和训练后各阶段返回受控样例。第一项任务有物理输出但缺有效标签，驱动拒收。第二项任务有按固定答案评分的结果。错误的终态修订号、账本事件或关系证据未能启动工作。两条路径分别在训练返回未知和调用方取消时中断。第一次回查交回错误所有者的回执，再次查询才收到原始结果。每个阶段只首次派发一次，两次回查，完成后重复 drive 只读已确认状态。

另外两条实拟合测试使用相同进程入口，各有八次真实本地请求。请求给本地响应服务，回复内容和独立评分键由测试代码固定。签名采用不同角色，但密钥、计划和测试进程由同一操作者控制。以下结果说明工程流程可以执行，不能估计真实任务的采用率。

| 观察 | 首轮改善的路径 | 首轮分布改变的路径 |
|---|---|---|
| A1 的两次行为 | read 得 1，abstain 得 0 | 相同 |
| 第一次拟合 | 冻结 4 条记录，两格均值实算为 1 与 0 | 相同 |
| B1 的两次行为 | 候选 1，恒定父代 0 | 候选 0，恒定父代 1 |
| C1 | 重开候选头，执行 read | 保留 abstain |
| A2 | 纳入已发生的 5 次任务，冻结 10 条历史记录 | 相同数量，回报历史不同 |
| B2 的两次行为 | 重拟合与现行行为相同，打平，保持 | 同样打平，保持 |
| C2 | 保留 read | 保留 abstain。此时测试键为 read，真实得分为 0 |
| 最终状态 | 16 条终态相关记录，首轮 7 个阶段，第二轮 6 个阶段 | 16 条终态相关记录，两轮各 6 个阶段 |

第二条路径展示了保持的局限。B2 上两个可选策略都选择 abstain，二者都错。拒绝没有优势的版本符合合同，但候选生成器遗漏了更好的行动。要改善这一点，首先应测试产生新候选的规则，同时保留完全相同的评价预算。不能用知道答案后的最优行动作可执行基线。

[子进程复查](../../codex-rs/hepta-agentd/tests/support/learning_restart.rs)最初在两个场景结束且宿主关闭后，针对各自的第一轮创建新测试进程。子进程从父测试持有的绑定和模型指纹重开收据与见证，检查完成态、头摘要和选择。采用路径重读训练字节并执行两项预测，保持路径检查旧版本。本段记录的是 8fdf99d 的测试边界。

## 同一子进程复核两代选择

[19e62e4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/19e62e44875afe0cd6e3e6474b56db5efba41044)把[第二轮日志](../../codex-rs/hepta-agentd/tests/support/learning_continuation.rs)保留到宿主停止后。每个场景的子进程从首轮完成记录取使用任务、执行代次和实际选中版本，配合独立传入的规则摘要重新构造第二轮请求和作用域。重开第二份操作与见证，分别核对预期头、已完成状态、六段回执和两代选择一致。两次都从磁盘读取 selection 与 checkpoint，核验与已选版本和已用任务的对应及回执摘要。两轮都写出恢复动作供外层复核。首轮采用的场景实际重载了所选模型，另一场景保留固定 abstain。第二轮只检验 NoUpdate，因而两个场景的第二轮都应复用第一轮模型。

[本次独立记录](agentd_cold.json)只含 Agentd 软件包，331 项通过、6 项跳过，含上述两项。测试用时 20.889 秒，含构建 59.9 秒。just fix 和 just fmt 均成功，前者对这三个文件无修改，格式化仅改 learning_restart.rs。Clippy 仍有警告。遵循仓库顺序未在格式化后再跑测试。前次三包 935 项包含这些用例的早期版本，不能将两个数字相加。尚未实测中断时的长期未决外部动作、独立防回退域、二次新模型采用或默认命令行整套冷启动。

## 构建实录

- [6efd463](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6efd463d47b77a7f9634c658d4622c9f5342e468)加入普通 Agentd 运行时、原生来源和连续操作检查。[554659d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/554659d0116a5c75770932086cacb1c4bb270aad)接入数据与训练结果。[7fdc14e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7fdc14e11032e5e2b8f961ca7473245bb27a35bd)和 [8fdf99d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8fdf99dc097e8fee40b00507961d85f5ba23d39b)加入集成测试。以上四段按联合版本验收。
- ROG 原生构建真实 Codex CLI。第一次五请求实验因测试授权服务只接收两个请求而失败。测试现在按明确的任务数量建立临时服务，原有用例保留原值。后续两轮场景各 8 个请求。没有修改生产授权规则。
- Rust 1.96.0，先构建 CLI，再以 [原说明](REPRODUCE.md)中的三个包执行 just test。此次 935 项通过、8 项跳过，含新增 4 项，测试进程执行 20.037 秒，含编译 54.59 秒。执行后 just fix -p codex-hepta-agentd 没改动本次 17 个文件。首次格式化缺少 DotSlash，按仓库既有版本安装并补齐固定 buildifier 描述后 just fmt 通过。12 个文件格式有变动。遵循仓库顺序，未在格式化后再跑 Cargo 测试。最终源码已逐个与提交比对，尚未执行全工作区与 Bazel 测试。
- 这 17 个路径含 Bazel 配置、已有文件和新文件。历史 86 份 Rust 记录另按 [2399047](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2399047e1810b88adcb018b7ec5642539c46a1c2)复算，不用本轮修改后的文件替代。

在有上述提交对象的仓库根目录可重算路径集合和最终摘要。

```sh
python3 -B - <<'PY'
import hashlib, json, pathlib, subprocess
data=json.loads(pathlib.Path("research/seven_cell_robust_credit/agentd_iteration.json").read_text())
files=subprocess.check_output(["git","diff","--name-only",data["base"],data["candidate"],"--","codex-rs"], text=True).splitlines()
digests={p:hashlib.sha256(subprocess.check_output(["git","show",data["candidate"]+":"+p])).hexdigest() for p in files}
assert digests==data["after"]
assert hashlib.sha256(json.dumps(digests,sort_keys=True).encode()).hexdigest()==data["map_digest_after"]
PY
```
