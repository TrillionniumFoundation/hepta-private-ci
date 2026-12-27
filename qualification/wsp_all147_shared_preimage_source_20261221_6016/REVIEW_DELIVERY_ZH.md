# 全 147 族真实来源共享逆像：待执行准备

这份交付完成了真实 checkpoint 来源绑定、完整策略切换输出、正常 Colab 子进程与归档封套。状态仍是 **SOURCE_ONLY**：本任务没有调用 factory、数值逆像、head、native、Actor、DP、训练或测试；尚未上传、plan 或 execute。已完成的 21 组合成资格只作为上游原件绑定，不重跑，也不把它升级成真实 319 状态全编译资格。

## 核心范围

固定共同父为 563ac58c…748a86。每族只改变它自己的一个 Q147 字，其他字固定于共同父；不能拿 e6 点替换共同父去计算其余 146 族。保存 H48 与 STOP/Call/Put 来源保持原全链，完整 non-Q 数字词素一致性必须先通过 factory。

原 59 件数据共 3,645,400 B。全部 147 原几何记录保留：52 空族与 95 非空族。新增共享编译器对每状态保存所有非空族的 target 获胜半线、inner/outer 交集，以及完整策略切换。安全动作之间的切换也保留；同 rank 切换原子处理。没有新增参数候选、策略价值求值或 NDU 最优性声明。

原 `planning_contracts` 只替换 admission stub 的函数体为完整 factory 调用。其他数学定义、五个已资格数学源、五个原来源读取器逐字不变。`FACTORY_DISPATCH_ONLY.diff` 与 AST 比对原件均在包中；完整静态 metadata 检查没有 import 目标模块。

## 封套与输入

普通 private-input 的两个固定 ZIP 均为 ZIP_STORED，不靠压缩率过限额：

| 文件 | 成员 | 字节 | 用途 |
|---|---:|---:|---|
| ORIGINAL_INPUTS59.zip | 59 | 3,654,844 | 已保存原始输入 |
| SOURCE_PREPARATION.zip | 37 | 365,551 | 18 模块、6 原数学源、9 资格原件、入口等 |

总量 4,020,395 B，每件小于 4 MiB，总量小于 8 MiB。科学 source 为 27,121 B，只内嵌这些文件的名字与 pins，不内嵌数据载荷。正常账户、当前登记路由、具体实际 plan 仍须在执行前核验；此前已成功的 CoreWSP 运行只提供预期 Python 映像来源，不证明新 runtime 必然相同或本次一定完成。

同一普通 child 的 CPU 软 45/硬 46 秒、独立 wall 60 秒、AS 1 GiB、FSIZE 4 MiB、单核 nice 15 不变。源码解包、科学 entry、精确编译与归档都在该 child 内，没有追加进程。worker 协作 CPU 40/wall 55 秒、两个独立 2,000,000 操作上限与 294 原数值绑定上限提前冻结；不能把两个有重叠的操作 ledger 相加冒充总算量。

entry 采用已验证真实 origin 的 ModuleType 源加载；不放开未绑定 pyc/cache。收集前和收集后分别核对完整源码/输入/解释器、资源与零 audit 拒绝。正常 provider 原始终态、自动输入 attestation 和 resource 文件仍需独立收集，source 自报终态不是独立 watchdog。

## 输出与失败

完整 state trace 固定为 319×28,416 B 加 10 页头，共 9,065,344 B；原始 STARTED/COMPLETED 事件完整后为 505,328 B。策略差分记录最多 275,113 B，包含每族初始 319 字动作和所有 rank/state 切换，不把它当作新候选权重。

所有科学输出按预定组进入四个不压缩归档，每件最多 4 MiB。额外完整 index 限 128 KiB、entry collection receipt 限 256 KiB、source receipt 限 128 KiB。即使两个自动产物都按 4 MiB 计，总声明封套仍小于 32 MiB。写失败、超时或硬杀时只报告实际前缀，不伪造缺失终态；没有自动重试、块续算、换 key、提高限额或第二场地。

## 旧解比较的边界

原 ALL147 是几何域，不是已完成的策略逆像旧解。完整 147 重复尾算法目前只作显式结构操作数比较，不能宣称已测 CPU 加速。

现成独立逆像只覆盖 Q56。它的 11 件原始参考文件完全不进入本次两件 private ZIP 或科学文件读集合。收集端只有在新 worker、entry、收集后门、source 及正常 provider 原始终态都完成后，才可冻结新输出 pins 并运行后置比较；最多四条整数边界关系。不一致保留为比较结果，不选第二点、不重跑新编译、不改旧结果。

## 现有独立静审与仍需完成的门

Neuron 已全文静审 factory、全 59 角色的只读 reference view、563a/e6 来源、95+52 域和 21 实际资格绑定，未发现阻断。HIA 已全文静审 28,416 B state codec 的布局、整数字段宽度、零字规则和无损还原，未发现编码阻断。两项都只是静态范围；不声称新 source/云入口或全问题执行已通过。

根仍需完整审阅新入口、普通 source template 差异、归档器、协议、封套和实际正常请求。准备完成不表示已获得新执行终态。详细数学、所有限制与历史 source docstring 的解释见 `METHOD_FOR_REVIEW_ZH.md`。
