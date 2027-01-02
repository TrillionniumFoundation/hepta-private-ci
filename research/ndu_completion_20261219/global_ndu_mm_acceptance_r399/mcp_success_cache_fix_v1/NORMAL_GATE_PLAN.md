# NORMAL_GATE_PLAN — SOURCE_ONLY / UNRUN

源：固定生产5425929c115f710c4e4b8f2662a6fb856a4b10a6 + 两文件后像。root提交后绑定实际完整commit/tree，不复用旧CI结果。本包不启动任何门。

1. create-only隔离完整checkout；核全源/当前Cargo.lock/固定1.96.0及正常依赖前件。不能因四新fixture不启动binary就删除同crate原回归需要的环境。
2. codex-rs中 just test --locked -p codex-mcp-extension；原测试与四新测试全跑，不只筛新增函数。
3. 若与core/common/protocol修复合并，完整just test须在FIX/FMT前完成。nextest默认filters/retries/features不改；完整失败/flaky retry保留。
4. 全部必要TEST成功后 just fix -p codex-mcp-extension；组合scope由完整最终变更决定。
5. just fmt正常入口。clean commit不能以NO_CHANGES冒称覆盖本补丁；沿已审正常formatter --base接口固定真实父5425929，或组合修复所需更早真实父，保存scope/输出，不篡改HEAD/index。
6. fix/fmt后不重跑tests；完整diff/双流/原JUnit/源码前后保全。正常owner的资源/环境/完整source准入独立完成。

本次0Rust/AST/H/CI/ref，既有授权由root统一执行；包只改codex-mcp-extension，不改core或协议类型。
