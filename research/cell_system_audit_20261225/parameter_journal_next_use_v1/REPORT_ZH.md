# 参数持久化与普通推理入口：实际验证记录

本次将参数代际读口、持久化 journal、恢复后的普通 SequenceReader 和 managed cell target 连接起来。
发布基于 c8cc5a3b5d117d8b02b4107f0420976e5244cb83，22 个实际源码文件的 SHA256 与 Git blob 身份见 FINAL_SOURCE_PINS.json。

## 已执行验证

- 初次完整 gate 遇到 E0308：测试把 Option 传给 Result helper。保留原失败，修复原 scope 提取后重新执行完整 gate。
- `just test --locked --retries 0 --test-threads 4 -p codex-hepta-agentd -p codex-hepta-infer-worker-host`：593 passed，10 skipped，36 个测试二进制，重试 0。
- 完整 gate 的原 job 为 `1a2ac525ca8-d253-24b75`；scoped fix 为 `1a2ac58bf64-d253-24c33`；随后 fmt 为 `1a2ac5c49e0-d253-24c9b`。三者均 exit 0，原 request/exit/witness 身份保留。
- fix/fmt 后没有再运行测试。完整保留 84,717 B 的 tested→final patch，完成源码差异审阅。非空白差异包括两个无后续使用的 test clone 删除、path module 声明排序及等价 match arm block。
- 两处与本轮无关的自动修改按原字节恢复；最终完整源码清单未发现本轮之外的改动。
- 原 final observer 因 Git index 字节变化而拒绝。保留该失败；v2 对全部 18,533 个 index 条目的 mode/OID/path 与固定 HEAD tree 逐项核对，并核对 stage、skip/assume 标志、HEAD 和 refs。观察过程中 index 保持同一新身份。此结果证明索引内容等价，不据此推断先前字节变化的唯一原因。

## 本片闭合范围

这组代码和测试闭合参数写入后、恢复后由普通 reader 消费以及 managed target 取用该 owner 的功能链。
本片不提供跨进程断电恢复实测、真实 native 更新后的泛化收益、完整成本门或 RSI 结论。下一 native 实验必须建立明确的新 owner 来源，并通过同一普通推理路径测量实际影响。

原失败、观察器版本差异和最终源码身份全部保留。各源码功能切片分别提交，机械整理单独提交；中间切片没有被称为独立测试通过。
