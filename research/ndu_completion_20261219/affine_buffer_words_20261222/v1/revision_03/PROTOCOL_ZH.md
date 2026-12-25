# Buffer R3：同次 fault 公式接完整 frontier 守恒

本根为 create-only SOURCE ONLY 修订；0 AST/import/simplify/parser/SMT/Native/编译/模型/H/Git执行。Root 审阅、正常发布后唯一派发新 v3 key。V1 与 R2 源、实际 UNKNOWN/H/原输出保持；PRIOR_FAILURE.json 继续绑定 V1，PRIOR_FAILURE_R2.json 绑定本次已闭合失败的六份只读原件。

## 固定来源和最小变化

仍为固定 d3e2c901 compiler、4e0225bf runtime来源、35,798 B 原 flat image、六原输入305,440 B、既有 Z3 4.15.4 和同Python。1080 compiler文件35,976,762 B、七继承源66,800 B、selection、输入和新源码首末核对全保留；不重编、不换installed或Final Native。

六个 Python 与 R2 逐字相同：binding、decode、reference、memory、bounds、qualification_cases。machine 只在原 run 首尾写 run_complete，实际运算、分支、fault/cutoff 和 pending 循环不变。新增 coverage helper；proof 接 f1 第四目标，receipt 核记录，entry 只加模块顺序及 source_revision3。完整 literal diff 和复用身份见 REVISION_03.patch/SOURCE_DIFF_AND_REUSE.json。

原七目标声明、query_once、differences 保持逐字；R2 的 f1 第二目标方法照旧。新方法仅替换 f1 第四目标的等价公式；另外十二目标及所有原模型语义保持。f3 的 bounds 与 coverage 暂不作同类约简，不能预告它们必在原时间内完成。

## 完整守恒与同次等价

FRONTIER_CONSERVATION_LEMMA_ZH.md 给固定 reference/machine/memory/State.fork 的逐分流证明：完整正常返回时 Dcoverage=¬R∨¬M 等价于 F∨Cr∨Cm。计数、终态数或唯一 guard 不能代替该证明；checked abort 已是终态，全部 machine fault 和两边 cutoff 必须保留。

只使用本次 reduce_memory_bounds 实际返回的 F′ 对象及原 H/原 F/原变换记录四元组。新 goal=F′∨Cr∨Cm；原 H 下 F↔F′，因此新旧 coverage 严格等价。没有使用旧 R2 部分 UNSAT、同次先前 Solver.check 答案或未来第六目标作为前提，也没有新增 Not(F) 假设或改变自由 u64 域。

原 lists、原 merge coverage、原 goal、完整 fault 及二十条 H 逐 AST.eq 绑定；固定九源 SHA 与完整 run 标记连接本次模型。九根原/新/partition/coverage/cutoff/fault及二十条 H 完整 sexpr/bytes/SHA保存，且 F/F′/H 必须等于同次 R2 记录。新 goal 原对象直接交原 query_once，保存脚本与 solver.assertions 仍逐结构对应。

## 计量、资格和原预算

新增 helper 每次只用于 f1：每边terminal/cutoff各≤128、fault槽≤4096；成功24次.eq、11次有限Boolean构造、29次sexpr，新增simplify/parser/check均0。每根已返回文本≤64KiB，总≤256KiB；attempt/return/字节/耗时/首错保留。B03再次核29根/≤256KiB哈希输入。超限未完成，不裁掉任何列表；文本帽不冒称内部printer峰值。

原 R2 纯工作32eq/17simplify/80sexpr/128KiB帽不变；两项方法共用原主60s。原四负例20s、外层160s（stdout后复核）、H180s/512MiB/CPU100不变；不加owner、资格层或额外查询。

B01到B10及原四指定SAT反例源码逐字复用。完整目标仍10cases/18checks=6SAT+12UNSAT/0UNKNOWN，主14+负例4；任何cap、未知、失败或未运行都实际非零，后续not_run，不自动重试。有限结果不冒充whole affine。

每查询1MiB、main文件18MiB、负例8MiB、metadata每件2MiB，成功39原件及最终32MiB/64文件帽不变。新增记录进入既有BUFFER_PROOF，不扩输出门。原tracked读256MiB及继承identity有限上界425,721,856 B分列，不把未逐字计量的identity读报成零。

## 封存与实际责任

SOURCE_FREEZE列完整新包；11个Python，其中9个模块按既定依赖顺序加载，另外原cases/入口仍受全字节pin。新root与qualification_run_v1独占；请求绑定本轮freeze和同一已实际存在的selection，旧key不复用。

首错/cleanup、proof保存、完整首末读、RESULT/MANIFEST/最终库存、stdout后deadline均沿用原代码。Root须实际核H0、全部持久终态/双EOF、39原件和每query独立result后才能报告有限完成；源码回读和这份引理不提供未来成功值。f0、loader/权限/硬件ISA、public lowering_refinement和whole affine仍未闭合。
