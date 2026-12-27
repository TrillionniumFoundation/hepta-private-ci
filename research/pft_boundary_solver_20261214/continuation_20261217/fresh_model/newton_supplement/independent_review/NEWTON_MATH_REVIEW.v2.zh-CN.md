# Newton-PCG 独立审阅 v2：初始异常记账缺口闭合

本稿是 NEWTON_MATH_REVIEW.v1.zh-CN.md 的增量结论，保留原 v1 观察，不将旧失败改写为成功。审阅者没有改求解源码、旧 v5 worker、训练数据或 Git ref。

## 1. 已核对的修订

相对于 v1，v2 将初始 state、初始梯度范数与首次预条件计算放入结构化失败处理。异常报告保留已消费 ledger、failure_stage、初始评价是否成功、未进行终态重算的标记与未改变的零参数。没有使用一个虚构的初始目标或梯度，也没有因为错误退出而判作收敛。

正常数学路径的目标、HVP、PCG forcing、Armijo、原坐标验收阈值及 10,000 mixed-oracle cap 未改变。增加的迭代 phase 字段只记录失败位置。核心注释由“certifies”改为“checks”符合 floating residual 的实际范围。

training runner 将构造前失败显式记为零 optimizer oracle；若有不在预期异常路径内的 fit 逃逸，则记 count unavailable，不把未知次数填零。该失败仍不作为合格候选。

关于旧校准元数据的措辞也已修正：calibration_tensor_cache_loaded=False、old_selection_calibration_metadata_read=True，以及未用旧元数据调整新求解器的标记，准确区分原 seal 元数据与新的校准数据评估。

## 2. 独立重放原两条失败路径

仅对本代理原先实际暴露的两条路径重新做独立诊断，未重复全部合成拟合，也没有跑自然样本：

- 初始 state 在 ledger.take 后抛出异常；
- 初始 state 成功后，第一次 preconditioner solve 抛出异常。

实际首轮 **2/2，0 failures/errors/skips，0.033154824 s**，Python 3.12.16／NumPy 2.3.5。两条路径都返回结构化失败报告，保留 objective_gradient=1、其他 oracle=0，accepted_steps=0、空接受轨迹、零参数不变、terminal_evaluation_attempted=False，并能通过禁止 NaN 的 JSON 序列化。核心字节前后完全相同。

原件：

- verify_initial_accounting_v2.py
- INITIAL_ACCOUNTING_V2_INDEPENDENT_RECEIPT.json

它们均位于 /tmp/pft_newton_independent_review_20261217/。原 observe_initial_failure.py 与 INITIAL_FAILURE_ACCOUNTING_OBSERVATION.v1.json 保留不变。

**v1 指出的具体计数传递缺口已闭合；本次独立数学／静态审阅没有剩余阻断。** 这只表示该补充符合已声明的数学与失败报告语义，不证明自然任务收敛或效率收益。

## 3. 冻结源与资格范围

| 对象 | 本地 Git object ID | SHA256 |
|---|---|---|
| v2 ce_newton_reference.py | efd476b6682661d3b544e2cb2b1d92c4a3fb9934 | 963d02e398b44c7e8eb1a615950fbbd3b6997b26ed122044c6cc739141eb8265 |
| v2 test_ce_newton_reference.py | 79cb6cf090afc55469434a176ba1a22af7eafdd9 | 2464f2bcb7ff45df63016bec5192ca25d8663bcc6cb88fb6ccafa74884167362 |
| 最终元数据修订后的 natural_newton_training.py | 3fc4f8559f1427f5d37e0781b5321b8f178c757d | b2e2c38b406ce6b7294303a4c4a4ff15c4bd8e93efcf9f7c2e686e20c208d88e |
| NEWTON_SOURCE_FREEZE.json | 6dfe80aaa69fa9fe0cc911c772b87578c0cb5d01 | 36cd0fee8c9191e7e7335d54159bc8c7744a8de7c009c8db525fbfc1e2388cba |

还读取了 code_audit 的 SYNTHETIC_V2_RECEIPT.json（d607012ca14637a9179515dc095a5be0fa288464；SHA256 141b6df8d41b3a8669d59fe50f3cd46b71567d7d0b8691dcd2043744fbe26583），其本地实际 14/14 由另一代理执行；本代理没有将其称为自己的独立重跑。

该 14 项回执的核心／测试 hash 与当前 v2 一致；其 runner 快照仍是元数据措辞修订前的 3fe47a6bd89d2eb6b477ea4ac257163f44536409。回执前后不变的声明针对它实际执行时的快照，不能据此声称当前最终 runner 已完成目标环境端到端资格。最终 runner 已在本次逐行 diff 中静态审阅；目标 ROG 上的 14+2 旧 Torch 兼容资格与自然九项执行，仍须各自的实际回执。

本目录的新增内容只在共享本地保存并计算 hash。Git API 限额期间没有继续 API 调用，没有声称这些本地 object IDs 已被远端接收。
