# 真实 F32 raw sidecar 的首次固定工具链运行准入

Root 已全文读取五份 Rust 候选、31,316 B Actions owner、5,493 B 末端留存脚本、工作流和完整协议。5,784 B owned-child helper 与此前已审原件逐字身份相等。17 件准备源已从固定 Git tree 00f5e69b9a3e5210b34bd90221a639a50ec43ac5 完整读回；12 件 freeze 输入重新核完整 SHA 与长度。

本次直接授权 task-owned GitHub Actions 的固定 Rust 1.96.0 官方供应、一次原 workspace Cargo.lock 的 locked fetch、一次 offline no-run 编译和一次新模块 filter。用户已授权研究开发、实验及自动推送；本次不需额外用户确认。ADMISSION 绑定新的 push before 144034f105c9f410c617544a280fd8ebdba9372f，只允许 run_attempt=1。原 source-only 协议作为历史准备原件保留；本文件与已授权 admission 明确补充首次执行状态。

底座固定92d7285263766dce888f7d18ec46f4e5f1960fa1，原426,853 B Cargo.lock及完整workspace/path/vendor不变。只overlay两原文件并增加三新文件。实际rustc必须为1.96.0、x86_64-unknown-linux-gnu、commit ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96；不以现有1.100工具链的兼容编译替代本次资格。供应或构建失败均保留原始失败，不改版本或依赖锁。

12个父控制包括4个真实SIGKILL阶段；另1个ignored child入口仅被其拥有者调用。验证201216B原始输出旁路文件、16KiB事件、真实journal writer锁、完整冷读、半写/落盘/提交边界、重复请求拒绝和字节篡改/链接拒绝。测试使用真实文件与journal，但不运行Torch/Pythia模型或native producer。原Q24字段及旧suite不执行。

原资源和输出预算照ACTIONS_PROTOCOL_V1.json执行：供应300秒、fetch600秒、build600秒、controls40秒；逐阶段wait4、单CPU、nice15；完整编译binary在控制前保存，旧源码/锁、全部到达raw/journal、完整日志、终态和失败前缀保存。Main1730秒及final60秒是硬资源上界，不被计作已经持续研究或实验了相同时长。官方工具链内部网络重试/断点续传与完整checkout/upload成本不能从owner调用次数推定为零。

源码评审尚不能替代编译或控制结果。真正模型producer、贯穿请求的generation lease、驻留权重恢复与生产发布仍需后续实际接线。编译或控制通过时也只关闭本次真实journal/raw控制范围。当前main相对固定底座的冲突审查已另行推进；此研究包不冒称已部署main。
