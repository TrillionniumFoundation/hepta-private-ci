# 新增保存 NPZ CE/稳健诊断交付
源码停写根：/home/qian-qi/.cache/ndu-staged-accepted-npz-ce-diagnostic-source-282018167c22-v1/core_review_v1。
SOURCE_MANIFEST.json：3546 B / e546bf5c8cdcbc005ec6b002eed90220341dc50fa85ad63bf15fc461b2b0944b。
29 payload 加清单共 30 件 / 202791 B；全部完整 UTF-8 回读与写入字节相等。
这是 SOURCE ONLY；作者没有 import/AST/资格/数值/模型/LP/云/HIA/Git 执行。
Root 仍是唯一科学派发和 Git 发布者；本请求未执行。

## 审阅入口
先读 PROTOCOL_ZH.md、SOURCE_BINDINGS.json、RESOURCE_PLAN.json。
运行新件是 run_ce.py、source/saved_ce_functions.py、npz_ce_budget.py、npz_ce_core.py、npz_ce_robust.py、npz_ce_io.py、npz_ce_study.py。
11 件 cheap r2 依赖/输入/stdlib 原文复用；原 interval_math 与两个原函数来源全文、robust 合同亦附原文。
RUN_ENTRY.patch 是旧 cheap r2 入口到新入口的 34 条真实增删、97 行完整 diff；没有改旧源。
SOURCE_BINDINGS 给出已有源 commit、精确 ROG 来源和 pin；Root 可用明确映射复用正常 ref 相同字节。
PUBLISH_GROUPS 提供完整复制时 7 组 463/333/409/415/454/459/77 行；实际 Git numstat 仍须独立小于 500。

## 实际边界
固定 3 个已选候选、1536 pair；原 63 输入与已通过 cheap 的八件完整输出首末读取。
原 160-bit/gamma5 舍入图及每 pair fresh cache 不变，完整图是 6150 次新 CE/log。
每 pair 两端 moment/CE、payload 与实际 COUNTS、新键数、所有 CE/cheap 负项均保存。
新增 ε=1/512 混合集合的 exact ratio/support 不再计算 exp/log；包络不通过不冒称真实下降。
原 TRACE/history 仍 false，new Armijo/五门接受为 null，不覆盖旧运行身份或重新采用模型。
每个 pair/root 先预约原语上界；actual COUNTS、释放额、Fraction、IO、CPU/wall 均单列。
300 s/512 MiB/CPU100；工作270 s、收尾290 s。原读/NPY/输出额度保持，最终显式18文件。
独立新 owned root/cache/result 不可预建；失败/UNKNOWN 不重放。RESULT 不能代替最终 actual H0。
theory_v2 已收到既定窄审的 core/budget/robust 路径；其尚未回传的结论不计为通过。
