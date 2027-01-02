# 根代理静态复核：语音首次执行包装

根代理已完整阅读 runner_common.py、stage.py、run_once.py、review_result.py、collect_evidence.py 和 build_bundle.py，并核对 WRAPPER_FREEZE.json、DRAFT_REVIEW.json 及独立静审。原 supervisor 使用此前已审的 7,348 B、SHA256 93f7bdc11eb7f1fc60ef07683aa40f2c3680a1b6616106c3beefafa3d5375278。

复核对象是 fe5051dd151987043acb296934b243a1f548f28a6a3fac8d44514c2d4e90bbda；科学源保持 9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474。已核对 create-only、450/540/600 秒边界、实际 cgroup 读回要求、ECHILD 后读取工件、选择先于 test、负结果与实际门回滚、科学完成和证据收集分别报告的路径。

这些公开文件不含私人 PLAN、输入 locator 或实际请求。完整请求与原始输入身份需从私有交接获取，不能从公开文件自行猜测路径。清单中保留私人文件的摘要，不含其内容。

这次是静态复核与此前已完成的 AST、原件身份检查；首次 staging 与科学执行尚未提交。ROG 正常 SSH owner 已停止，本地执行器随后离线。当前没有远端实际 cgroup、科学结果、输出 ZIP 或编译运行的新增通过声明；离线期间也没有执行 just fmt。环境恢复后应读取原维护作业终态，再依照唯一已冻结请求执行及读回，不能将未知作业换键重放。

公开证据包只有在真正生成并读回后才有发布资格；原件与投影必须分别标注。语音质量仍由固定原目标和实际结果决定。
