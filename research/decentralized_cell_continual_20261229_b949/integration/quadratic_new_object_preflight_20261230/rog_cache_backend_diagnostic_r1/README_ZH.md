# 新缓存 dispatch 诊断对象：供根审查

本对象已有实际执行源码、精确原输入清单、create-only staging、两阶段 H 命令、原件接收名册和零模型控制。**尚未在 ROG staging、未运行真实 dependency/dispatch 资格、未准入或执行任何模型前向。**

## 当前完成的实物

- 原 r3 失败完整原件：提交 72409585357f6f2426b39a859c88c0fbb643117b。
- 独立只读来源／缓存保存审计：提交 0d6c5a5d8b4740c2cd61d14d02f7ae1588e33521；24件全文读回，原旧／新留存范围均无隐藏原数组。
- 当前代码保留原 43 文件及原 28 pin、原种子2941、100批顺序、checkpoint/state 与严格原 cache hash 算法。新科学对象至多 A100+B100 前向，0fit，0backward，0validation。
- 两个零模型 capability probe 必须先观察到 A 与 B 的实际 ATen capability 不同，B为DEFAULT；不能将 flag 存在当生效。A 必须精确复现 r3 摘要后才准B。
- 所有100批最终hidden/labels保存原字节；15处中间模块点只读hook在同次调用内采集。全批中间摘要、仅第一批中间原字节；不存在完成200次后再加的追踪前向。
- 原07539的 controls_final/EXECUTION.json：14/14标准库控制真实通过，exit0，0.879538335秒，源前后完全一致；没有Torch或NumPy导入。原 controls/ 保留首版13/13，之后只增工作目录完整大小门及对应控制，不将两批加成27项新科学证据。两个变动文件的旧源在 controls/source_versions/，与原 SOURCE_BEFORE SHA相同。
- 新源码语法由纯控制compile核对。prepare_staging.py亦单独compile通过；并未在ROG执行。原项目just fmt尚待执行，不冒称research Python经ruff格式化。

## 审查入口

1. PROTOCOL_ZH.md：全部设计、预算、停止条件与声明边界。
2. RUN_DRAFT.json：run_admitted=false；根批准前 execute 必须拒绝。
3. cache_coordinator.py：原session持有／收尾、零模型资格→A精确重现→B、raw readback及统一110秒截止。
4. cache_capture.py、cache_trace.py：实际原cache_hidden调用、原28pin／状态／窗口绑定及非改值hook。
5. cache_compare.py：留存原字节hash链／float32 word比较，不额外调用模型。
6. SOURCE_INPUTS.json、SOURCE_SCOPE.json：原43文件／10项实际runtime来源与完整SHA。
7. prepare_staging.py、STAGING_PAYLOAD.json、H_SOURCE_STAGE_SPEC.json：新目录只建一次，stdin payload完整固定。
8. H_INPUT_STAGE_SPEC.json、H_QUALIFICATION_SPEC.json：仅复制原件／零模型依赖读数，已备精确argv。
9. H_EXECUTION_SPEC_TEMPLATE.json：唯一待根批准 RUN SHA占位；当前不能执行。
10. LITERAL_ARTIFACT_ALLOWLIST.json：实际文件名、缺失／额外项拒绝、完整终态联合验收；不能仅看FINAL.accepted。

## 明确未闭合

真实 wheel 的 DEFAULT覆盖效果、真实Torch hooks兼容性及A能否重现r3仍未运行。若能力不支持或A不复现，保留真实前置／部分结果而不改设置或重跑。它不是原四种子拟合的替代物，也不能证明历史backend根因、BP优势或模型质量。完整解释与官方primary参考见协议；原exact门继续保留。


## 最小后继修复

有效 dispatch 同时出现在 show_config 动态行，不能要求这一个字段跨臂完全相等。当前源按唯一已核能力行作严格比较；其余全文不变。新增两项控制，本后继16/16实际通过；详见 DISPATCH_CONFIGURATION_FIX_ZH.md、CONFIGURATION_LINE_FIX.patch、controls_dispatch_fix/。原07539未派发，当前仍未派发。
