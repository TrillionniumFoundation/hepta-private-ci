# 2026-12-09：原生边界修复、实际云环境与仍未完成的数值接线

观察截点为 2026-12-09 19:20 UTC（用户时区 14:20）。这是持续工作中的证据更新，不是结束报告。本文只追加已获得的实际结果；仍在执行、只有静态审阅以及尚未实现的项目分别标明。

## 1. 已获得的新增结果

| 项目 | 实际结果 | 已支持的结论 | 尚不支持的结论 |
|---|---|---|---|
| A：原 Neuron 历史输入与资格读取 | 原始红色门 2 项真实断言失败；修复后 7/7；同候选 Neuron 全包 468/468 | 原历史 input/checkpoint、当下 owner/witness 校验及有界回放的具体实现通过这些测试 | 不等于该 trace 是策略梯度，不等于已接通 Action/Outcome 信用 |
| B1a：原 committed input 来源 | 6/6 窄门通过；完整 Agentd 包 415 项中 412 通过、3 项在启动 codex 前失败 | 保留实际原 owner/input 的新接口已执行；完整包失败原因有原日志 | 不把该完整包写成绿色；不把已完成样本重跑以覆盖失败 |
| B2a：一次 prefix/suffix | 5/5 原基线、10/10 候选、Intelligence 全包 92/92 | 返回原 ports/oracle，保留总期限，拒绝交接和 suffix 过期；原七阶段路径保留 | Agentd 的原 permit 跨交接、数值 producer、实际 RNG、派生 capture/reservation 仍须接通 |
| B3A：已确认 learning ledger 只读作用域 | 4/4 窄门、完整 ledger 包 175/175；另 1 个原忽略测试 | 绑定真实 writer 后端、原 witness、完整当前 frontier 和中毒状态 | 不等于 B3B 的实际运行时接线或全局撤销租约 |
| signed mutation A/B | 同一因果序列由 1P/3F → 2P/2F → 4P/0F；修复测试夹具后新完整包 136/136，另 1 个原忽略测试 | 对应的预检查与写入后不确定状态分类修复有原生证据；完整包名单与旧 136 项完全相同 | 原 handoff 的时间失效并未因此闭合；有限受控 driver 失败不冒充真实 OS 丢 ACK |
| Agentd 跨包 CLI 依赖 | Python CI dispatch 回归 10/10，just fmt 退出 0，格式前后 AST 相同 | CI 选择 Agentd 时会正常构建实际 codex，并覆盖旧的可执行文件 override | Python fixture 模拟 Cargo，不是原生 CLI 编译；原生构建与 3 个失败目标仍另行执行 |

CLI 依赖修复已经直接基于主线 `7b19b2269f57776d464d0f5364dd601a2765ba2b` 发布为 [草稿 PR #8307](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8307)，head 为 `a15eac6cc02d116ce6176cd38becec405ed58294`。已从远端逐字节读回两个修改文件。没有把整个 ec884 开发分支并入主线。

## 2. 根独立核对的原件

下表的 SHA 是完整文件 SHA-256。测试数量由完整 JUnit 重新解析；源码前后状态、原件尺寸与 SHA 也分别核对。

| 原件 | SHA-256 | 独立核对范围 |
|---|---|---|
| A Neuron 全包 RESULT | `f175bc207927d93ebf2b9d76535f24d81178331889aa4b1e5795ffef5d31b517` | 原 52 文件、完整 XML、22 个候选/数值输入；该短全包阶段没有取得 live cgroup 观察，不能借用早先窄门观察 |
| B1a 完整包 attempt 2 RESULT | `582466091724a06dd024cc526818b2673847c58939ef095f175ca8ad00f00ba9` | 72 个原件；三个失败均为原 resolver 找不到 `codex`，尚未达到被测业务行为 |
| B2a Intelligence 全包 RESULT | `160d854400eee78abe53f8ffe6dbf9835481f3c583edd5c7eb035fb1424dca8b` | 26 个原件；92 项、0 失败/错误/跳过；5 个源码及 13 个封存输入前后相同 |
| B3A ledger 全包 RESULT | `e9b94d979c4d2eb9fe0ff0a126928f67977053a6f4dae0031ce9ca0ac8768b7d` | 26 个原件；175 项全过；5 个源码及 13 个封存输入前后相同；实际 100% CPU/8 GiB/nice 10 |
| 新 signed/fixture 完整包 RESULT | `a949b2fd2c48d124d854cd8f9cfef7d210b0fd3abbe1a4b92a3851f0b98d2a0b` | 5 个核心原件、16 个精确源码、旧/新 136 个测试身份；完整内容归档仍在同版本只读回收 |

监督器完整包的实际资源观察显示峰值达到 8 GiB，`memory.events max=2369`，`oom=0`、`oom_kill=0`。这表示发生了内存压力，不能表述成毫无资源干扰。修复候选保留了 12 个测试根：9 个操作入口、2 个成对进程、1 个守护进程。原保留清单包含 779 条路径、134 个独立 regular 内容对象；socket 等特殊对象只有元数据。它不是跨文件原子快照，也不是可恢复运行进程的映像。

## 3. 正在进行的组合验证

B1a 的 CLI 前置在同一原 22 文件源码树正常调用现有构建 helper，验证 Cargo package/target/source 与完整二进制 SHA，保存独占的 0500 副本，再让原三个测试使用同一副本。没有把别的源码树中的同名文件当作本次构建产物。该补充验证不会改写原完整包的 412P/3F。

动态 NDU/Neuron 作用域候选仍须完成自己的原生 5 项基线与 8 项候选门。B3B 在另一个完整精确源码树组合 B3A、动态作用域和 live-owner 接线，共 16 个文件；其顺序是 4 项新运行时测试、9 项原 lifetime/owner 回归、本树 CLI 构建、完整 Agentd 包。静态审阅通过不计作这些原生测试已经通过。

B3B 的具体目标是让参数/拓扑提案使用实际已安装的 learning writer，持有原 NDU/Neuron 读取作用域，并在该作用域内读取实际当前时钟与 verifier。不能接受另一份“同内容”的 writer 或队列里带来的旧时间。descriptor bootstrap 尚未切换，真实上游 enrollment、dataset/artifact 的更新方式及外部撤销边界仍是后续事项。

## 4. PRED1：实际 Kaggle 环境与前瞻版本调整

本轮只提交了一次标准库环境探针，原 Kaggle kernel 为 `150840098`、notebook version 为 `1`。原提交身份已核对；第一次只读取件遇到 `REMOTE_COMPLETION_UNCONFIRMED`，底层是 transport error，保留原失败后从同一身份恢复取得原件，没有再提交探针。

实际云原件 `pred1-preseed-env.json` 的 SHA 为 `9702e026d7faa53e23ed3c392ece63bf2ea77193c2c1738d257754c3ecbb8e8a`：Linux x86_64、Python 3.13.18、预装 NumPy 2.1.3、磁盘可用 20,940,525,568 字节。探针没有 import NumPy、没有安装包、没有模型调用、没有任务数据、没有抽取确认种子。

因此原定 NumPy 2.3.5 条件不满足，但不能据此宣布 Kaggle 不可用。下一步明确审核使用实际 2.1.3 的环境 port；原 vendor 源码、requirements 文件和数学/统计门槛保留。所有实验臂使用同一实际环境，原数组完整保留，不宣称与 2.3.5 比特一致。Rog 只读 verifier 同样有精确版本检查，不能静默用 2.3.5 代替 2.1.3；现有兼容解释器/环境正在核对。

PRED1 的科学训练、确认与 seed 仍为 0。任务效用尚无新正面结果。已通过的可逆扩大与历史可区分性结果，只能支持其具体线性/状态性质；不能替代固定任务、固定成本和独立确认集上的效用增益。

## 5. 控制超时：不能用扩大容忍窗掩盖原因

原 dense handoff 诊断实际完成了训练和 durable ACK，但后续原 clock currentness 失效，未到达全部 CURRENT/recovery 断言。observe 到 finish 的一次实际间隔为 2319 ms，超过原 2000 ms 条件。仅看到这个总时长，不能把它全部归因于某次 fsync 或锁等待。

新增诊断候选只在原调用边界保存有界 monotonic 事件，区分 owner 锁的请求、获得、释放前、释放后，以及 registry/drain 各阶段；scope 结束后输出。锁请求到获得包括调度延迟；unlock 位于释放前/后的两时间戳之间。另一线程可以在释放后记录写入之前已取得同一锁，因此记录区间的表面重叠不等于两个 owner 同时持锁。日志尾部序列化仍会占用运行时线程，必须承认观测扰动。

这里还有一个契约边界：如果允许操作系统在 observe 后任意暂停进程，任何有限 2 秒阈值都不可能保证所有执行必然满足。取一个超过 2 秒的合法暂停即可构造反例；公平调度只要求以后继续，也不排除这次有限暂停。因而安全拒绝与有条件活性是两个不同命题。优化可以在明确的运行条件下减少失效；不能通过悄悄延长阈值、重置原 deadline 或重做未知动作，把这一点写成无条件闭合。

## 6. 对细胞架构结论的影响

这些结果支持保留现有的真实 owner、不可复制准备态、原 witness 与明确失败分类，把固定七阶段入口拆成有期限的一次性准备与续跑。它们还不支持“七类功能角色已经成为七种自主细胞”，也不支持已经获得真正 RSI。

下一段最直接的能力缺口仍是 B2b：实际 Neural 数值进入 scorer，随后形成完整概率分布，分布封闭之后才取得原 RNG 的一次 draw；新 Q 必须同时供 Intuition、Eval 和 PRED 来源绑定消费。只改变 signal digest、只换 utility 而保留旧 CounterBased 概率，均不足以证明动作受到 Neural 数值影响。

LEARN 还有独立的数学缺口。当前 `drive × activation` 历史统计即使完全准确，也不会因保存了正确 owner 就自动成为 policy score 或 RNN Jacobian。每种可塑参数都需要先定义要估计的学习目标、对应资格迹、动作/反馈配对、量化与裁剪误差，再用实际收益实验验收。此前局部信用分析中的秩、延迟和均值丢失结论继续有效，不能用新的存储正确性结果把它们删掉。

当前远端主线尚未合并这些草稿。审计 PR #8293 的三条 CI 仍为 pending 且所查 blocking run 没有 job 记录；新 PR #8307 的三条 CI 为 queued。没有把排队状态当作通过，也没有为取得绿色而重复触发已执行的模型实验。
