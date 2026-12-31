# 原 joint 上传失败：独立保存记录核验

本次 root 使用保存的原始文本完成 902 项检查：56 条完整 phase 记录的原序列、逐条 SHA256 链、固定 binding、27 次调用的唯一结束、精确纳秒 BigInt 单调顺序、前十块 RETURN 与第十一块 RAISE、诊断时间落入失败调用区间，以及六份完整源码/上下文的身份接合全部通过。核验没有发起 provider 或科学计算。

原始异常路径已按完整 Engine.run、_stage_private、upload_private_archive 和 CPU600 prepare_remote 源码审阅：上传异常直接进入 problem/refresh/finally-disconnect，不会返回科学 wrapper 的执行行；prepare_remote 仅建立 stage/claim。原请求通过该调用链的科学 dispatch 为零。该结论不来自单纯缺失日志，也不等同于资源释放证明。

第十一块 262,144 字节 PUT 的远端效果仍未知；offset 为 2,621,440。后续唯一 stage-inspect 的 claim/archive/request 三个单独读取为 ABSENT_THIS_READ，status 读取为 ReadTimeout，尚不能据此关闭原任务或盲目续传。source-family 修复和正常资源恢复继续推进。

完整含私有 H 启动身份的诊断包已保存 Library 为 ndu_r382_joint_upload_diagnosis.private.zip；这里保留可公开到本私有研究仓库的原始日志、观察结果与独立 verifier，不发布 launch_nonce。原始整包 SHA256 为 d42c4ae84fd69196f20fd2d206f068186b4b766bd13bc54dfbf1e18d04ce969f，740,373 字节；未据此声称整个 SDK/宿主环境已审计。
