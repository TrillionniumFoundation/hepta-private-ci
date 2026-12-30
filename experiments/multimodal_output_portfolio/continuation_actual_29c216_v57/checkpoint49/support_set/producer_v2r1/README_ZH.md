# 概率约束 NDU：完整支持集 v2r1 producer

本包是 bb5098 的独立关闭时钟修订；只改变运行入口的两处关闭启动次序和新任务 namespace。三份数学模块、固定输入、理论、资源值和数学结果 schema 全部原字不变。原包完整 ZIP、MF、正式待审 normal 保存在 provenance，旧包不修改也不派发。

本包实现 root 的 active-set 内层方法：完整值组前缀、严格有理 KKT 判定、两个直接 Q96 根、最优值包围、精确可行 qhat 及价值/名义 law/h/β 导数区间。它是一个新的固定输入实验源码；原 b972 方法、旧实际 14 例/8 负例及其宽度状态不改。

**状态：SOURCE_ONLY_NOT_EXECUTED。** 作者只作全文静读、AST、JSON 对象/字段、源码与输入 SHA、ZIP 字节核验。没有 import 或执行 producer、数学原语、isqrt、reader、H、模型、native 或 Git。

## 四个活跃文件

| 文件 | 责任 |
|---|---|
| `source/as2_exact.py` | 严格有理数与 JSON、有限算术计数、Q96 整数根构造 |
| `source/as2_support.py` | 全并列组前缀、raw moments、逐原子 KKT、q 与导数区间 |
| `source/as2_producer.py` | 唯一20例 registry、每例完整结果、β=0 分支、失败 journal |
| `RUN_PRODUCER.py` | 小型独立 child 入口：source/input 前后全读、create-only 保存、有限工作与关闭 |

独立 saved reader 由 runtime_hia 在 `runtime_hia/probability_dual_active_set_reader_v2` 编写。它以 pairwise 方差和端点平方验证，不导入本 producer，不运行 selector 或 isqrt。该 reader 的独立源码与 actual 不在本包内预填。

## 固定输入与实际工作量

原 b972 的 14 行完整保留，原始 `FIXED_INPUTS.json` 单独原字保全。新增六例正是 root 指定的非均匀常值、并列最低值、零支持阈值、阈值近邻、排列和极小正 β；没有增加其他数学案例。

固定 registry 有 20 例、61 原子、40 个完整并列组前缀、127 项前缀坐标检查。19 个正 β 案例各构造 Z 与 R 两根；β=0 构造 h(h+Cfull) 一根用于右侧 β 导数，合计 39 根。所有前缀都保存，包括未通过理由，不能找到一个合格支持后提前退出。

直接最优值区间来自 Z=MH，不从 qhat 的目标值或 τ 反算下界。qhat 保留严格可行的原有理公式；不裁剪再归一化。只有 q 的包围区间使用已证 [0,1] 相交。τ.lower=0 不改变有效值/q 的保存，但依赖 1/τ 的导数明确为 null / Q96_TAU_LOWER_ZERO；β=0 单列右侧导数，不加 epsilon。

理论承诺是在精确算术及资源帽内完成时的值宽度，不能据源码推出实际执行成功、运行更快、导数机器误差界、共享策略训练或外层全局收益。

## 运行与保存

根安装并审阅完整源码后，可使用 `NORMAL_PRODUCER.future.template.json` 的新任务路径，填入本版完整 manifest SHA；此文件目前是未来模板，不是已发请求。小入口内部工作/关闭/绝对时间为120/60/180秒，CPU90/120秒，AS256 MiB，单 CPU、nice15；每文件3 MiB、总32 MiB非退款输出帽。H建议 normal210秒/512 MiB；实际是否采用由 root 最终 carrier 审定。

纯函数入口：

```python
journal = {}
result = produce(complete_fixed_input_bytes, admitted_producer_manifest_pin, journal)
```

调用者必须保留完整 input、正常 result 或异常 journal。小入口已经保存 INPUT、SOURCE_BEFORE、SOURCE_AFTER、RESULT、ARITHMETIC 与 receipt；失败保存 FAILURE_PREFIX，不能将部分 records 作为正常20例结果。它不实现 H 启动、源码 installer、远端归档运输和独立 reader 编排，root 后续须绑定完整 normal/start/status/stdout/receipt/source/archive 才能宣布实际资格。

所有成功与失败写入都 create-only，先预留不退款字节，再完整写入/fsync/目录同步/读回；最终 source pin/token 一致。硬关闭仅保证当时已经 fsync 的文件，不能承诺一定产生最终归档或 receipt。原 b972 结果不会被读取或重分类为本版实际。

## 审阅材料

`INTERFACE_ZH.md`、独立 reader 同字 `RESULT_CONTRACT.original.json` 和 `RESULT.schema.json` 给完整来源、严格字段与分支合同；`FUTURE_EXECUTION_CONTRACT.json` 给有限调用/算术/保存帽。schema 只检查形状，独立 reader 仍须检查规范 Fraction、真实来源、所有前缀/KKT、根端点平方、可行概率及导数区间。

最终理论 47d227 原字、初稿 fd85 原字及 Stop/折扣修正补丁全保留。旧组合输入 273d 和最终组合输入 3ac15 只在 theory 引用不同，14+6 数学行原字关系单列静态记录。完整 source manifest、whole ZIP、AST/JSON检查和原件 readset 在 delivery 中保全，actual 仍为 null，root/producer/reader flags 未填。

## AS-B01 修订

工作 SIGALRM/SIGXCPU 进入处理器后，先以 once-only close_clock 启动关闭时钟，再抛工作异常；因此 produce 内层失败字段和入口 traceback 格式化都在关闭闹钟之下。入口捕获其他异常时也先 close_clock 再格式化。finally 再调用不会延长期限。原+180秒总期限及最多60秒关闭预算不变；触发关闭闹钟直接 os._exit(124)，不被 BaseException 保存分支吞掉。

普通数学异常在抵达入口前，数学层的原失败 journal 处理仍受原工作闹钟保护；若该阶段未完成，新的工作处理器会先启动关闭钟。没有修改数学层以伪造额外算术结果。完整两行源差分和 AST 去改动同一性见 REVISION_ZH.md/REVISION_METADATA.json。
