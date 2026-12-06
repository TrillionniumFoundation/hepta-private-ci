# 原有 Hepta CLI 的真实动作采集

## 实际完成

Mac 上原有 Hepta provider CLI 在原登录环境下实际运行一次新请求，完整回合返回后，采集器校验同一回合中的最后 agent_message 与原 output-last-message 文件，严格解析整个 JSON 为两个预声明候选之一。它没有从文本截取 JSON，没有复制登录凭据，没有改动原模型配置或用户规则。

原始任务 `LIVE_TASK_01.json` 在调用前冻结；host_metadata 不传给教师。问题是当前接收器对损坏的已知生命周期 DTO 应怎样处理。它选择了预先声明满足要求的 fail-closed 候选。`REAL_ACTION_01.json` 记录原 job、输入/输出摘要、事件类型和实际 token 统计。

实际 wall time 30.105318083秒，CLI child exit0，一条 agent_message，完整thread.started→turn.started→item.completed→turn.completed。CLI 报告 input_tokens=20303、cached_input_tokens=0、output_tokens=68、reasoning_output_tokens=15；仅记录汇总计数，没有读取或导出隐藏推理内容。119字节 stderr 原样留在原主机，摘要在记录中。

## 明确能力范围

这是 operator-owned-external-cli-record，权限为 DENY_ALL。它不是 NativeObservedTurn，不是 Memory Replay grant，不是 ModelUpdate lease，不是独立 useful gain；这条请求也未被编进训练或保持样本。它证明真实 Hepta 输入/动作已被绑定并持久化，不证明实际训练更新完成。CLI 自带网络重试策略保持原默认，采集器只启动一个原进程，不能把它说成一次底层 API 请求。

## 持久化和复核

创建新私有 attempt 后先同步父目录，再持久化完整任务、schema与intent；模型开始前创建原 stdout/stderr 文件，每收到一个有界 chunk 就 append+fsync。原始输出保持私有，公开记录只给操作元数据与摘要。未知、超时、重复 attempt、越界消息、输出不匹配、非候选动作都拒绝产生成功观察。

`REVIEW_AND_FAILURES.zh-CN.md` 与各 native_attempt 目录保留独立复核发现、原测试失败和最终8项通过。strong SIGKILL 回归在真实 chunk fsync 后立即终止 recorder，检查日志前缀仍在且没有伪造 STATUS/OBSERVATION。
