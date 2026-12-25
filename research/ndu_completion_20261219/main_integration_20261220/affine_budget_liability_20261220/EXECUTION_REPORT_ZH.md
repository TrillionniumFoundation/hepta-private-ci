# 原仿射 NDU 硬预算合同：一次精确核对的执行报告

## 1. 实际完成的工作

固定源码在 Git commit `45d60996366ad2da9e0dd3385a03134d9fe6e0a4`、tree `59c698c6feb03124e8adf13becb69276da158550` 发布后，使用已配置的 ROG 普通 CPU 执行了 **一次**预定 Fraction 检查。检查返回 **PASS**，checker 原始返回、外层 driver 返回与运行服务终态均为 **0**；没有自动重试。终态记录时间为 **2026-12-20 08:36:29 EST（13:36:29 UTC）**。[RESULT.json](RESULT.json)、[运行观察](execution_once_45d60996_20261220/RUNTIME_OBSERVATION.public.json)、[ATTEMPT.json](execution_once_45d60996_20261220/ATTEMPT.json)

本次验证的是[理论正文](../AFFINE_BUDGET_LIABILITY_CONTRACT_ZH.md) §5 的一个有限算例：随机接受或收费拒绝、真实开始费用、不同完成时刻及两个不可互换的资源维度。它连接原仿射 NDU 的硬可行支持假设与费用责任合同，没有把 entropic 目标、成功条件分布或资源上界代理当作原期望目标。一次算术运行不能证明真实提供方已经执行物理费用上限，也不能证明实际多模态 encoder、actor 或生成器已满足本合同。

## 2. 决策结果与三项错误目标

检查用完整收费时间流计算每个路径的回报，再与一步 affine Bellman 式比较。接受、收费拒绝两分支的概率各为 \(1/2\)，对应路径净回报为 \(3/4\)、\(-11/160\)。正确 REFINE 值为 \(109/320\)，STOP 值为 \(7/20=112/320\)；严格 STOP 优势为 \(3/320\)。这里是合成效用单位，不是准确率、任务质量分数或真实生成输出。[RESULT.json](RESULT.json)

| 实际核对对象 | 精确 REFINE 值 | 对同一 STOP 的选择 | 解释 |
|---|---:|---|---|
| 完整实际 affine 核与独立路径收费流 | \(109/320\) | STOP | 两种计算完全一致 |
| 仅保留接受结果并重新归一化 | \(3/4\) | REFINE | 删除拒绝事件改变了目标 |
| 省略拒绝结果的实际服务费用 | \(57/160\) | REFINE | 费用不完整 |
| 把实际开始费移到结束时刻折扣 | \(67/160\) | REFINE | 收费时点改变 |

接受概率为 \(p\) 时，固定例的正确值为 \((131p-11)/160\)，REFINE 严格优于 STOP 当且仅当 \(p>67/131\)。程序核对了阈值及该点的精确相等关系，并核对固定 p=1/2 时的严格 STOP 选择；阈值两侧的方向来自上述线性公式。没有依据运行结果修改概率、效用、费用、阈值或步数。三项错误目标与正确目标的不同选择都是执行前已经写入的检查条件。[PLAN.json](PLAN.json)、[check_contract.py](check_contract.py)

## 3. 未知账单与两维资源责任

固定预算为 \(B=(5/8,7)\)，完成预留为 \(m=(1/16,1)\)，一次 REFINE 的真实总责任上界为 \(R=(3/8,4)\)。第一个分量是本例的费用单位，第二个是 token；它们分别检查，不能通过一个分量推导另一个分量。程序对接受与收费拒绝两个路径各核对 7 个账务状态，包括实际生效前预留、开始费确认、账单仍未知、最终真实用量、完成操作预留与完成结算。接受、收费拒绝的本次实际 token 用量分别固定为 4、1，完成操作另用 1 token。[RESULT.json](RESULT.json)

| 状态或反事实 | 精确结果 | 本例检查结论 |
|---|---|---|
| 开始费已经确认，账单仍未知 | \(C=(1/8,0), L=(1/4,4)\) | 尚有真实责任 |
| 保留未知责任时的自由预算 | \((3/16,2)\) | 不足以接纳同额的新物理调用 |
| 错误释放未知责任后的表面自由预算 | \((7/16,6)\) | 会错误接纳第二次调用 |
| 错误接纳后，两次调用及完成的实际总暴露 | \((13/16,9)\) | 两个预算分量均被超过 |
| 原接受路径最终总消耗 | \((7/16,5)\) | 在预算内 |
| 原收费拒绝路径最终总消耗 | \((5/16,2)\) | 在预算内 |

第二次调用的反事实仅检查资源准入条件；本例最多两决策的 controller 并不允许再次 REFINE。逻辑拒绝也不等于零费用。程序中的普通事件标签只表示人工例的预定事件，没有调用真实 AuthBus owner、账单服务、并发事务或持久化恢复实现。

证明的逐路径结论仍以前文 B1 的真实上界和 owner 事件真实性为前提：已发生但未入账的消耗、未来可能产生的责任及必要完成费用必须全部覆盖。拒收一张超额账单不会撤回已经产生的成本；timeout、cancel、unknown 也不自动消除责任。

## 4. 固定源码与执行方法

执行目录是新的私有任务目录，运行过程没有访问现有 Git checkout、Rust 源码队列、数据集或原 v4 请求。四件文本通过有界 stdin 交付，driver 在启动 checker 前计算实际长度和 SHA256，并核对每件 Git blob 身份；执行后再次核对四件文本，变更集合为空。原始上传件保留了执行时的完整四件文本，包含当时仍写着“尚未执行”的理论版本，不能把报告更新后的正文哈希回填到那次输入中。[SOURCE_MANIFEST.json](execution_once_45d60996_20261220/SOURCE_MANIFEST.json)、[UPLOAD.json](execution_once_45d60996_20261220/UPLOAD.json)

| 固定输入 | 字节 | 执行前后一致的 SHA256 |
|---|---:|---|
| 理论正文，执行前版本 | 19,098 | `5e7df86121141825e840fd68c41079f40c859e25af710547ff7527df229269db` |
| PLAN.json | 2,073 | `3e65b390944b34fce544ea45d9edf1cdad5c595f4307a992cfdd540d001c5576` |
| check_contract.py | 10,283 | `65e8973834a3f2438262e11bff56412125642e18ae81c2d681501078dae220ff` |
| REVIEWED_SOURCES.json | 5,191 | `7841de9399723154102dcdd9bc76e1bfabd7ddbaa8da3010550dcb197d3e7f65` |

实际单次子进程为：

~~~text
/usr/bin/python3 -I -B check_contract.py --output RESULT.json
~~~

运行服务 job 为 `1a293ab05af-774e-c73d`，固定幂等 key 为 `ndu-affine-budget-liability-45d60996366a-42f4-once-v1`，request digest 为 `c1b9091431a2e07844329ff9d122d5212e1912aecbe3b245e59ca0c3a308b873`。首次请求未复用旧 job；本次只启动一个 checker 进程。driver 源为 4,424 B，SHA256 `d8d8639a0faa90b9b255e57e7563f09ec13fd1b0c0387c600d768b22b025e741`；完整 stdin 为 43,863 B，SHA256 `3c8e304c0b9172779f1893783842c28373497bdf87c256081e6b86cc7bc62ec0`。[DRIVER.py](execution_once_45d60996_20261220/DRIVER.py)、[运行观察](execution_once_45d60996_20261220/RUNTIME_OBSERVATION.public.json)

执行使用普通 CPU，不分配 GPU。checker 和 driver 没有模型调用、网络操作、Cargo 或云 SDK；通过连接器上传和回读文件本身是远程传输，不应把这次运行描述为“完全没有远程操作”。

## 5. 真实计时及包含关系

| 测量范围 | wall 秒 | CPU 秒 | 包含与排除 |
|---|---:|---:|---|
| checker 内部 | `0.00038655009120702744` | `0.00038495000000000196` | 输入身份、计划解码、精确算术、结束身份检查；不含进程启动与最终结果写出 |
| checker 子进程 | `0.02915352489799261` | `0.028647` | 包含解释器启动、checker 内部工作和结果写出 |
| driver pipeline | `0.02971558179706335` | 未单独报告 | 包含输入解码、私有文件写入和 checker 子进程；测量截止于 pipeline 结果文件写出之前 |

这些范围是嵌套关系，不能相加，也不能把约 0.030 秒称为连接器请求、排队、SSH、文件上传及原件回读的完整端到端成本。上表来自实际原件的计时字段，没有重跑取得更好数字。[RESULT.json](RESULT.json)、[PIPELINE_RESULT.json](execution_once_45d60996_20261220/PIPELINE_RESULT.json)

## 6. 原件、公开表示与恢复

10 个远端原件均完整回读到 EOF；单件、整件长度与 SHA256 已核对。退出证据与 witness 绑定同一 job 和同一私有 nonce，witness 的 `exit_sha256` 对应原始退出件。运行状态为 succeeded，未 timeout、未 cancel；stdout 为 2,484 B，stderr 为 0 B，均无截断、无日志错误，并标记 complete、durable、synced。[公开退出件](execution_once_45d60996_20261220/exit.public.json)、[公开 witness](execution_once_45d60996_20261220/exit.witness.public.json)、[完整 stdout](execution_once_45d60996_20261220/stdout.log)、[完整 stderr](execution_once_45d60996_20261220/stderr.log)

公开的 RESULT、SOURCE_MANIFEST、PIPELINE_RESULT、ATTEMPT、DRIVER、UPLOAD、stdout、stderr 均保留原字节。退出件及 witness 仅删除私有 launch nonce，并增加公开投影说明；它们不是原件的同一哈希，witness 指向的原件 SHA256 也没有被改成公开件的 SHA256。运行观察为明确的选字段投影，不发布账户目录与完整传输请求。[ARTIFACT_MANIFEST.json](ARTIFACT_MANIFEST.json)

完整请求、start/status/read 结果、原始退出件、witness、10 件回读响应及固定四源另存私有恢复包。原 MCP JSON 文本字段原样保留，未把超出 JavaScript 安全整数范围的 fingerprint 先解析后重写成伪原件。恢复包 `COMPLETE_RECOVERY_ORIGINALS.json` 为 163,100 B，SHA256 `534dcd31376d43f160252ee1023e2da184ed5469d9974755aec63023a80c3b1f`。本地环境恢复后，只进行原件写盘与哈希比对，没有再次执行 checker。

本报告新增的是已冻结合同在一个精确有限例上的实际检查证据。物理费用上界、多资源 owner 一致性、真实时钟/未知责任反馈及与真实 encoder、生成器、actor 的接线，仍是独立需要落实的工程条件；本次没有把这些条件改写成已完成。
