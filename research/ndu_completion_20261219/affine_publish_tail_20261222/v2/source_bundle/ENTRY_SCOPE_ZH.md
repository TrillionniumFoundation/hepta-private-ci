# Publish-tail projection v2：唯一实际入口合同

本包是 source-only 修订，尚未创建宿主目录、导入候选或执行任何 H/SMT。Root 唯一物化、发布 ref、授权和派发。
运行根为 /home/qian-qi/.cache/ndu-affine-publish-tail-checker-source-282018167c22-v1/revision_02，输出为其 qualification_run_v1，原 v1 目录及 H1/UNKNOWN 原件不改。

## 装配和运行
MATERIALIZATION_MAP.json 的 17 件目标均 create-only：16 个固定业务文件加 SOURCE_FREEZE.json。
freeze 完整16项共129580 B；加2417 B清单后131997 B。发布支持文件不冒称运行时实际消费。
使用原 /usr/bin/python3.14 -I -S -B，固定旧 selection 的 path/hash 原样。
QUALIFICATION_REQUEST.json 是类型完整的新请求模板，key 为 ndu-affine-publish-tail-qualification-282018167c22-v2。
它不含新H成功字段；Root只在源码/独审/物化全文相同后决定派发。不能重用旧请求或把新结果覆盖旧结果。

原入口相对 v1 仅 ORDER 加载 projection，其他源码加载/准入/末核/失败/输出逻辑逐字相同。
projection 与其余六个 checker 一起 纳入内层 source_identity，且外层 freeze 同时锁全部9 Python和来源计划。
原11继承模块、6实际输入、1080 compiler来源及已有Z3身份仍由原门检查。
原 f3 的39原件首末各完整读取；旧tail失败的4 JSON/index只在源码审计时读取，新entry不重读或借旧PASS跳过目标。

## 本次唯一逻辑变更
完整模型原计算不变，仅追加100个字事件记录；第五目标由有限25事件的严格投影替换。
17个空间guard仍在目标中，任何失败形成反例；原28H和所有外部byte观察地址保持。
归约的正确性依赖 PROJECTION_REDUCTION_ZH.md 的明确有限归纳及固定核源码审阅。
它不是未归约公式直接求解成功；proof/receipt显式保留 direct_solver_result=null。
前四目标、ABI、三mutant和三个模板拒绝仍须在本次完整执行，不能引用v1局部结果填通过。

## 正常计划与失败
13 cases/9 queries的顺序和预期见CASE_PLAN。正常预期4 SAT/5 UNSAT；当前实测结果为空。
任何UNKNOWN、timeout、结构拒绝、source变化、收尾错误或负例不符均非零，未运行项保留not_run。
原单query20s/proof60s/outer160s/H180s、512MiB/CPU100、IO和最终输出帽全部保持。
新增归约54rewrite/256byte/17guard及partial计数见BUDGET，不把它隐入“无费用”或旧计数。
是否在原时限内完成仍需实际执行；该源修订不保证成功。

## 旧事实与独立范围
V1_INDEPENDENT_REVIEW_ZH.md 是对旧28件交付及必要原源的独立报告，本文作者同时是v2实现者，因此它不构成v2独立审阅。
READ_IDENTITIES.json 的43件264864 B含旧28交付、10父/历史源、5实际索引/元数据，未宣称重读全部13实际输出。
旧第五query UNKNOWN/timeout和8未运行病例保留。新独审由另一个agent/Root按实际冻结源码单独给出。
完整f0/affine、loader/caller到达性、硬件ISA、原子发布与生产采用仍不在已证明范围。
