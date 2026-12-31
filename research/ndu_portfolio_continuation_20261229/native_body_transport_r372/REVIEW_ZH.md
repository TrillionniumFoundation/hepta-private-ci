# 原请求上传失败与执行边界

本包保存 CPU600 原请求 `ndu-r372-native-body-endpoint-poll-282018-colab-v4` 的完整原始阶段文本、上传异常、正常执行/观察/收集输出、关闭计划拒绝结果及校验所需源码。42 个成员逐项保留原始 UTF-8 与 SHA-256。

原阶段链的 36 条记录、17 个闭合调用及独立上传诊断表明：首个 262144 字节 archive PUT 抛出 ReadTimeout，异常退出 staging，未到科学 wrapper 调用。已审读的实际适配器控制流支持这个原调用范围内的结论。远端部分上传是否发生仍未知；原正常记录仍为 RECONCILIATION_REQUIRED，资源释放未确认。

正常 close-plan 因适配器和 runner 源码族与关闭入口固定版本不匹配而拒绝。该计划的管理器记录为 0 次 provider calls；未修改固定版本条件，未调用关闭动作，未第二次提交科学任务。

本地一次 saved-byte 校验完成 111 项身份与记录链检查，用时约 0.04 秒。它没有新增 native forward、模型测试或 provider 操作。54 次 forward 是此前固定实验菜单的预算，不是本次已完成结果。

原 execute/inspect/collect 与 plan-close 的 H 生命周期记录保存在 INPUTS.private.json 的 tool_result_objects 成员；其中按工具返回对象序列化，原文件文本与 stdout 独立成员保留精确字符。H 工具结果内的主机观测时间保持原值。

后续需要正常运行时提供与实际源版本匹配、保留所有原请求与账户/资源约束的恢复路径；本包不给予重放、覆盖不确定上传或直接调用 provider 的权限。
