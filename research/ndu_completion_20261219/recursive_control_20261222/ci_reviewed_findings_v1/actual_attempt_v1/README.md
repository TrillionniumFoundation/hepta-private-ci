# CI 守卫：首轮实际验收，扫描超时未通过

## 实际结论

本轮 18/18 守卫测试通过、0 skipped，其中三个 fixture 使用正式 Codespell CLI。唯一的全仓扫描达到既定 900 秒上限，正常返回失败；**完整 CI 修复验收尚未通过**。

本地 Git HEAD 为 a09f6a410113eea200c5d4651d1c61d8dc7e0fea，源码 overlay 等价于47eb21856141407325ff2097c3b71cb140cfe87e，再加五份 CI 候选，共28个路径。它不是更新后的21b整合结果，也不是 GitHub Actions 的成功记录。

Codespell 2.4.3 来自固定官方 wheel。桌面下载的三次不同传输失败完整保留；同一官方 URL 在 ROG 取得340736字节、SHA256 af2505b335e8573dbd2d384d1c4ef498f4006f4ba2d6fceca01e55b91f52628a，经过六块完整传输后离线安装，未改变候选源码。

正式任务 `desktop/1a2ba9b0715-49c7-318d` 的 H exit=1，终态及双流完整、持久化。守卫内部记录 TimeoutExpired、native completed=false、returncode=null；native stdout/stderr均为0字节。这不能解释成没有扫描，因为输出可能有缓冲。

失败后的28候选字节仍相同。原计划成功分支中的56文件二次验证和 Git status/diff-after没有执行，未计为通过。原源、配置、三个精确 skip、900秒上限及已知诊断多重集没有扩大或减弱。

## Root 独立复核

229项保留证据检查全部通过，覆盖119个成员pin、8个原始 H 请求及完整日志、17个验收输出、固定源码和正式测试名称。本次 Root 检查没有启动新工具实验、扫描或模型。

首轮 Root helper 把 `final_candidate/CI.patch` 当成第六份源文件，读取不存在的 input pin 后抛出异常。它实际是五文件补丁的保留审阅件；修正筛选后完成检查。异常与原 helper 保留，候选源码未改。

## 后继工作

在同一 checkout、同一官方解释器/CLI和原参数上做一次短、有界的栈及当前文件诊断，确定实际卡点后修复。原900秒失败不重写，完整门不会因单元测试成功而被标绿。

原始材料在 `ACTUAL_ORIGINAL_UTF8.json`；`ROOT_REVIEW.json` 明确区分 evidence checks passed 与 qualification_passed=false。
