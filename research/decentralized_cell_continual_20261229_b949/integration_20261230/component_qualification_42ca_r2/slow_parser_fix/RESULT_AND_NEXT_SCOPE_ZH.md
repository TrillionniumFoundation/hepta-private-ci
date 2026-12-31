# 原日志后验验收与解析控制结果

固定解析源码为 `3efcbf26fd63118cb5c17da077fc4d1a941bbb32`，在执行前已发布并逐文件读回。它没有启动任何工作流。原 run 52898434824 / job 163767088104 的 GitHub 结论仍是 failure。

## 实际离线执行

原8个编排控制加4个读取本次原日志的控制，合计 **12/12 passed**。unittest报告0.580s，完整外层进程0.979116871s。原始CONTROLS.log为5256B，SHA256 `527932dd8921f42e03aa91e981f05b09fe621a157476c0c1df02c9db6fc37f8b`。五个执行源码与23个原artifact成员在执行前后逐项散列完全一致。

新增正例直接读取原客户端114046B及采用58891B日志，严格固定其SHA、run/source和原命令退出码；它们不是模拟通过。临时目录中的负例是原日志的明确改写副本，覆盖TRY 2/FAIL/FLAKY、缺失/重复/无关PASS、重复RunID、slow数量不一致、零/不递增/超出完成用时的阈值、PASS后的进度和文件身份变化。负例不创建新Rust执行证据。原8项编排控制中的命令打印来自受控runner替身，不能计成真实Rust/CLI操作。

## 独立后验读取

VERIFY_ORIGINAL_RUN.py在首次执行前已固定为Git blob `398879f2aa13f4b44b2156a07a225f3df4e49ad6`。它核对原SOURCE、run/attempt、clean HEAD/tree/parents、两份锁文件、每阶段固定argv/退出码/原始log bytes与SHA、同源CLI完整前后身份，使用修复后的命名解析器读取两个真实nextest运行。结果在独立POSTHOC_VALIDATION.json（5026B，SHA256 `751d52e7e7222b6af6df2a9475b85e258630c997cfc8949ceb3377d68beb6bff`）。

后验认可原客户端4项和采用3项，采用中的3个first-attempt slow提示均对应唯一正确PASS。CLI build单列0 tests。原cases=false、ADMISSIONS/全job失败、未启动fix/fmt与空patch没有被改写。没有新的Rust、CLI build、teacher/MCP或模型执行。此结果仅解释固定3a173源码上的原执行，不能转记为新组合源码通过。

## 后处理安排

不为旧3a173再启动单独冷编译或重复七项测试。按根代理当前安排，最终组合源码应另行固定，使用其同源CLI完成原相关完整target验证，随后一次执行相应scoped `just fix`，最后 `just fmt --base cd2e213602ab13db218fd2ca5eb43e29c934fc1c`。后处理的实际源码、全部日志、差分和未复测状态必须独立保存；不得将补丁覆盖到不同原blob的新外部模块。这里没有创建该后继工作流或提交派发请求。
