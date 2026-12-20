# Stage 4 与 constrained96 actor v2 独立审查

## 结论

Stage 4 和 actor v2 无剩余源码阻断项。实际 tokenizer / CPU preflight、GPU 生成、192 条完整原件回收仍为 pending；source 冻结不能替代执行通过。

| 来源 | 精确身份 |
|---|---|
| Stage 4 manifest | 05956a3f8dd580a6ceeb55ef6b74653c42aa9f11fa1dde85ccb72b5041ce9603 |
| actor v2 snapshot manifest | 2bb135e1ba0194f91a5d5aeed44aea7c55370bff1871e39197a988c7ea099c80 |
| run_cloud.py | 79d4778a64a17a1b66de43ee624c5607f5ea2145bf7e4c3e8883d6a02b9af6ae |
| cloud_task.py，111,823 B | 1c080620bce591baf8fb2cbab135086f2555c0224a481e76e719e84c4c7ec9bb |
| PLAN.json | 8cd7c85f9aea0bbe65fa3cd34ba34257d73523adda685b39a052bdf310faff1a |
| INPUTS.json | 39fabb894605438224f11fd1ff08f3fb0c6da3655b0662c9c6eed13d1b77185b |

已逐项核对 snapshot 的全部 24 个当前/历史成员。bundle 经 AST literal-only 检查：嵌入 actor、原始 PLAN/INPUTS、七个依赖源码和身份表完全一致，没有执行 bundle 的 exec。环境重连使 /tmp 快照消失后，repo 已在持久 workspace 的 ndu_review_snapshots/constrained96_actor_v2 恢复相同字节/manifest SHA；这只是源码快照恢复，没有重做实验。

## 输入、模型与目标隔离

96 输入与 free cohort 原件逐字相同。模型 revision、权重完整 SHA、RAM transport、prompt 字符串、temperature=0.7、top-k=20、top-p=0.8、initial/refine seed base 2026122900/2026123900 保持一致。FSA、逐 mask 的 n+1 上限、score 观测、raw initial 传入 refine 是明确的新生成动作，不声称原无约束分布保持不变。

库声明新增 tokenizers==0.21.4，原 free96 真实执行账本观察值也是 0.21.4。Torch 使用 provider 版本并记录实际身份，不能在执行前假定与上轮相同。actor 记录 Python/平台/libc、依赖、GPU、参数数目/dtype、资源限制和 loading_info。

packet 字段严格限于 mask 文本、长度/SHA、index、split；索引连续，三个 split 各 32。输入不含目标、参与者身份、critic 权重或评分器。refine 只见对应 initial 的原始合规输出。本审查不读取 scoring targets。

## 三项失败账本修订

1. 独立审查发现同步前异常未保留可测墙钟。v2 在 handler 保存 elapsed_since_call_start_to_failure_seconds 和 failure_phase；物理/GPU 未知成本继续保持 unknown。
2. 独立审查发现 global finalization 会误标最后成功 call。v2 完成本 call 最后 checkpoint 后清空 active 引用，再进入 finalize；marker/绑定失败只标任务失败。
3. repo 自审补充：decoded 后、gzip 前持久化实际 token IDs/count、raw SHA、score reduction 与 whole-decode 耗时，output_retained 仍为 false，避免存储失败把已知 token 成本降成未知。

已审阅实际 AST 分支的 3 项无模型定向验证及 receipt，没有重跑既有 FSA/admission 或该验证。每次 dispatch 前保存 intent；PreparedDecode 只允许一次调用；同步 callback 先保存物理完成，再验证完整 scores/raw。记录与 OUTPUTS 原子替换成功后才计 retained。不存在 retry、replacement、清洗或投影。

序列/score 验证失败时，未保存的 raw 或完整支持不能称为已回收。此时 output_retained=false，保存已观测状态、失败信息与未知项。只有 passed 路径可以要求 192 条完整原件；有失败账本不代表失败调用也有完整原输出。

## 完整计时边界

| 字段 | 范围 |
|---|---|
| generation_call_wall_seconds | prompt/tokenize/prepare 前，到 score reduction 与 whole decode 后；包含 intent checkpoint、同步 callback 写盘/归档。 |
| score_reduction_wall_seconds | dense scores 到全部 finite support 与 canonical 统计。 |
| whole_output_validation_wall_seconds | tokenizer binding 与整段 decode 等式检查。 |
| output_persistence_wall_seconds | pre-gzip 已知输出 checkpoint、gzip、record archive refresh、OUTPUTS 写入；不含随后最后 metadata checkpoint。 |
| 两个 failure elapsed 字段 | 到 exception handler 的已观测 call/persistence elapsed，不声称成功调用完整时间或 GPU active time。 |
| cuda_event_span_milliseconds | 包含 host/device gaps 的事件跨度，不是 active-kernel 时间。 |
| task wall | manifest 在 checkpoint 入口采样；最终 stdout elapsed 包括最后 archive refresh。末尾 metadata checkpoint 保留在 task wall。 |

字段有包含关系，不可无区别相加。raw7/uncertainty10 本轮共用 score capture，不据此声称生产观测开销相同或时延改善。

## Stage 4 与固定原件

每条完整 JSON 流式进入 gzip，保留全部 finite support 与 ties。最多八个 4 MiB part，逐 part、完整 compressed、decoded bytes 均有长度/SHA；decoded ceiling 每条 512 MiB。失败的部分字节不建 complete index。

八个固定 tar.gz：0=metadata+original manifest；1=tokenizer originals 和可容纳时的 token table；2–7=record parts。空 archive 也创建。原始未压缩 tar 每档至多 16 MiB。下一次 dispatch 前预留最坏八个 4 MiB part；不足先停止，不用新调用赌空间。

精确十二个 provider artifacts 为八档，加 ARCHIVE_MANIFEST、RUN_MANIFEST、OUTPUTS、PREDICTIONS_FIXED_BEFORE_SCORING 四个 JSON。无 glob/model-cache 递归。原 tokenizer 两文件、完整 token table、实际 token offsets 与 EOS 均可独立重放。

持久化使用 file fsync 与 atomic replace，没有 directory fsync；本审查不宣称断电跨文件事务耐久性。最终刷新失败时小 RUN_MANIFEST 记录失败，不能把旧 archive 与新小 manifest 拼成成功集。

root 发布精确 bundle 并授权唯一 request 后才能 plan/execute；先核 plan source SHA、12 artifacts、colab/sunfo/T4/600 秒上限与空 effects。600 秒是上限，不是要求持续计算。成功还须 provider 终态/释放、全 archive/file/part/gzip/decoded 核验、192 calls 账本和独立语义 admission。未知/失败只沿原身份观察，封存标签保持关闭。

审查活动：0 模型、0 GPU、0 远端执行、0 标签、0 重跑既有边界测试。

