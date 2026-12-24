# 最小 r2：父端精确路由

v1 的最终装配24件保持不动，Root 确认未派发。独审 F1 是唯一确定阻断：原 dispatch 模块强制旧 finite-backtrack-work schema，新 literal plan 合法地采用 robust-vertex-finite-backtrack-work schema，两者不匹配。

## 修复范围

只新增 e96_saved_outputs.py 的精确 robust schema / 用途注释 / 拒绝标签。仍只接受 science，仍加载原 saved_outputs.py 的 fraction、interval、minus、over 四函数，并调用原已审的新 e96_backtrack_saved.check。没有调用旧 saved_outputs.check；该未调用函数中的历史 schema 不扩大为本次缺陷，也不改旧源。

其余十个 Python 与 v1 逐字相同。MATERIALIZATION_MAP 的 external 去掉旧 dispatch，local 加入新 dispatch；LOCATIONS、新五请求和外部 receipt 模板改用独占 v2 root/key。文档、来源清单、预算与 manifest 相应更新。原 PARENT_TO_ROBUST.patch 保留为父源→v1 的历史差异；新 V1_TO_V2_CODE.patch 仅表示这次运行修复。没有更改 core、state、admission、十项有限案例、五门、固定网格、目标、rho、CPU/RAM/期限或输出上限。

## 只读相邻检查

已在实际源码核 collect_once→e96_saved_outputs→e96_backtrack_saved，collect_once 传 science 子计划；contract 和新 dispatch 只核同一精确新 schema。已静读原 saved_outputs 四个 primitives 及其 check，确认这里只复用四函数、没有调用其旧 phase router。已审的 parent/state/reference/registry/rows 未发现第二处这种旧 work-plan guard。此为源码审阅，不是运行资格或科学成功。

## 字节与资源差异

94 external +12 local+实际先决包+审阅 manifest=108；metadata 后仍110。完整固定 payload 仅按新旧 dispatch 的字节差调整。最大读取395次，仍在768次；保留32MiB读、8MiB写、原科学3000s/2GiB/CPU200/4GiB。精确派生字节数见 BUDGET_BOUND.json。所有来源均首末按原身份核对；未知或失败仍不能升级为成功。
