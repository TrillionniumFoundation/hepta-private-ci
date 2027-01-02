# 内容条件真实 owner 执行协议 v1

本文件与 `SOURCE_FREEZE.json` 一同冻结。它是新 backend 的功能资格，不复写旧 native 或训练实验。发布结果必须保留失败、未知成本及未完成条件，禁止因结果不利而重试、改阈值或变更样本。

## 1. 来源与输入

`BASIS_PINS.json` 指向固定基线 1eae859c89457baaaa51ecaa8a1913b37c08a3ee 下 102 个已封存源文件（678,104 B）；装配时逐文件验原 bytes/SHA，复制到其规范 import 路径，不修改任何基础源。新实现独立冻结。源前后再次核验；旧 binary 缺失的已知路径回执另行保留，科学代码 native 调用数固定为 0。

`INPUT_SPEC.json` 的 17 个逻辑私有文件合计 859,559 B，只含 policy 的 16 个文件与原 `train_bank.json`。可作为一个私有 ZIP 交给执行器，但必须按白名单、成员大小和原 SHA 全部验后解包，不能增添 terminal、未知 native 或原始未来帧。入口前后完整核验全部 17 文件；这些完整文件读取属于主机 I/O，不伪装成一次编码。

仅执行两个预选请求：

- `davis:train:bear:w0000`
- `davis:validation:blackswan:w0000`

该既有模型与银行是历史开发材料，不能据这两个请求声称新泛化或无历史选择。银行包含其他 train capture 的已知配对损失；查询 capture 必须排除。读取 test past 容器的文件身份不等于读取 test terminal 或用 test 选策略；本轮没有 terminal scoring。

## 2. 数值与接受合同

task 使用原 profile 六元组和原资源价格，仅资源 profile digest 绑定实际模型/适配器。任何另一 rho、beta、价格即使 bank/task/objective 元数据自洽，也不被本 backend 接受。所有计划点值及完整 setup 值必须有限且位于 [-4,0]；响应键集必须精确覆盖实际合法目录。

Decimal precision=90；每根固定 280 次二分，283 次 residual 调用，成功根残差 <=1e-70。十计划八槽各八根，加选中计划共同 setup 根，共 81 根、22,923 residual 调用。setup=1,322,923 ticks；根数、eval 数、precision、残差容差与 cost rule 均由响应准入复核。

选择规则为 Decimal→binary64 最近舍入后取最大、同点值取原目录第一项。保存全部 Decimal 值、binary64 字、每根日志、完整 setup 值与实际主机秒数。不提供数值区间或严格全局 gap；统计条件误差界为 null。

两次真实 `_paid_query()` 分别执行初始内容导出与返回后的 freshness 检查；每次计入原 policy read_log 的完整容器/返回切片字节，记录其主机耗时。predictor 的额外银行读取、根数和 host time 单独记录。声明经济 ticks 与物理四轴、host cost 分别列出，不声称覆盖了真实硬件总价。

## 3. 三条实际轨迹

两请求各正常运行一次。bear 另运行一条 crash/resume 轨迹，不能把恢复后缀重复加成第四条轨迹。

正常轨迹：真实 setup；真实两 ticket decision；八个槽；清理未终止成员；关闭；读取 outbox 两次；本地 ack 两次。需要每个神经 root 进入前的独立 hook 证实 batch 已 pending、整批预留与余额守恒，且独立 MAC/neural/events 合计等于 owner 实际账。若合法策略恰为无输出且未执行神经生成，保留实际结果并报告未覆盖本轮所需的真实生成路径；不能强制换策略或判为环境失败。

crash：在第 0 槽 `owner.complete_batch` 返回后、JointForward 本地 state 更新前核对 DB slot=1/local slot=0，保留实际 owner/frontier、神经 hook、预测费用，再真实 `os._exit(77)`。这不是注入一个假成功结果。

resume：全新进程，新私有输入根只有 POLICY_MANIFEST 和 model_assets。调用原完整 portfolio restore；四成员 epoch 各增一，revision/state/binding/status 不变。metadata freshness 拒绝旧响应；实际 `admit_batch` 拒绝旧 epoch 且余额不变。已提交策略引用可从新 frontier 继续，无 raw 请求调用、无 predictor 重算。末态模型/decision payload 摘要、所有输出字节、槽费用、四轴成本、余量和 used_operations 必须与正常 bear 相等。controller 审计记录含真实 epoch 与计时，最终 controller 的逐字节相等不是通过条件；崩溃边界已提交的语义状态必须保持。

每个正常请求在真实已提交响应上做纯合同负例检查：非有限/越域、缺目录项、错误 precision/root/evaluation/residual/cost、伪造统计界/native/generated observation，以及三类自洽的新 task。检查须 0 新模型调用、0 新根且 owner 不变；它们不是独立质量实验。

## 4. 固定工作与时间上限

三条完整最大轨迹合计：

| 量 | 上限 |
| --- | ---: |
| Decimal predictor | 3 次 |
| 成功 scalar roots | 243 |
| residual evaluations | 68,769 |
| 神经 root 调用 | 30 |
| dense MAC | 7,518,720 |
| stem events | 1,428 |
| 新逻辑 float32 输出字节 | 156,864 |
| 新训练更新/反传 | 0 |
| native 调用 | 0 |

单轨迹最多 32 owner operations、4 MiB retained serialization；模型输入装载、额外 JSON/SQLite 文件体积和重放输出另外记录。每份证据 JSON 上限 4 MiB，预测 durable value 上限 65,536 B。单请求可以选择较少输出，因此实际工作不能按上限冒填。

入口全程 wall-time 上限 240s，crash 与 resume 子进程各最多 120s且不得超过入口剩余时间；外层整树监督建议 300s。1 CPU affinity、线程1/1、逐进程 RLIMIT_AS=16 GiB。只接受执行前已实际观测的两个 exact CPU 环境元组：(Python3.12.3, Torch2.9.1+cpu, NumPy2.3.5) 或 (Python3.13.18, Torch2.14.1+cpu, NumPy2.4.6)。优先可用 Colab；记录实际三版本，恢复子进程复用同一个 interpreter，仅比较本轮同环境的正常与恢复路径，不继承旧环境数值资格或断言跨版本输出相同。原模型 generation 仍绑定原源码/权重，不把环境扩展伪装成重新训练或重建银行。执行包装器独立提供/核查 aggregate memory 配额；入口只记录实际可观察的 cgroup 值，无观测则 false，不能把逐进程 AS 当整个进程树 2 GiB 证据。实际公共运行回执须说明外层采用的限制。

## 5. 失败、保留与报告

任何未知成本、超时、内容/版本改变、无可用经验支持、数值残差失败或真实 owner 操作失败即停止本次运行；没有自动重试、退费或把部分工作填零。保留真实 ledger、adapter/predictor history、hook、错误类别和私有详细回执。pending/failed owner 不可由本方案清空重跑。

私有 SQLite、模型状态、生成字节与含私有绝对路径的命令/traceback 不入 Git。可发布经过逐文件审查的科学 JSON、内容 SHA、数值/费用和公开运行摘要；如有投影须保留原件 SHA 并明示。没有模型重新训练、质量评分或外部送达；`external_delivery_acknowledged=false`。

通过仅表示“真实内容→冻结经验响应→合法新动作→真实生成→实际预算/outbox→新进程恢复”这条有限路径完成。两内容的点值是否不同、动作是否相同都按实际值报告；动作改变与 NDU 比其他策略更优不属于功能通过条件。后生成内容条件核、随机耗时/失败、校准与全模态目标仍开放。
