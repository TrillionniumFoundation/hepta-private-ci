# R12 原请求的提交前路由与构建身份待恢复

这是中间状态记录，不是科学完成回执。固定科学源、原小域目标与 14 门没有改变；云端 execute 为 0，ROG 科学启动为 0。

两家正式 plan 均在提交前拒绝：Colab 返回 COLAB_SOURCE_LIMIT_EXCEEDED，Kaggle 返回 NO_READY_ACCOUNT / 401。后者诊断中的 remote_effect_unknown 属于认证 refresh 操作；本请求未调用云 execute，也没有科学提交未知。

已批准的 ROG 回退只需重建 provider 标签，保留全部科学源和 manifest。该元数据构建首次 H process_start 与同幂等键恢复均超时，尚未取得 job ID。随后对原报告路径、旧/分页 job inventory 与 host_health 的只读恢复均返回 Internal error。不能据此认定构建从未执行，也不能把 UNKNOWN 写成成功或已回收；没有改用新键重放。

唯一构建 key、预期报告路径、原 stdout、路由耗时与逐次错误保存在 PRE_EXECUTION_ROUTING.json。原包构建本身已于 b61f0a7 完整归档：UUID 8c2ddbcd-893b-4cfa-a6f9-362bd6f801f8，0.395990051998524 秒，0 科学。当前新增 UNKNOWN 只涉及 provider 元数据，不涉及编辑器或 ODE。

恢复后仍须先核对精确 payload 及仅 provider 行差异，协调 R7r2 的实际资源终态，再沿原唯一请求执行。科学最多 20 solve / 3140 step / 20 query / 2 observation，180 秒科学、240 秒 worker、360 秒完整外部监督和实际 B+768 MiB 资源合同均保持。没有为平台故障放宽数学门，也没有另选目标或候选。

另行纯数学结果已发布 3708e368736e5c1686b0db38cde99f2fa4c8529e：固定理想金融 g 单调，理想中心化漂移≤c；保存多项式仍保留 2εδ_g 余量。该结果不改变当前 R12 的冻结实验。
