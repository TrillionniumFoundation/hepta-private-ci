# B44：NDU、学习与 neuron 的真实消费者，以及会话恢复所有权

## 主要结论

现有仓库已经具备若干真实产品消费者，不能概括为只有类型和接口。Agentd 的 verified-context 请求确实经过 Control 调用 NDU V2 evaluator；LedgerWriter、评估发布组合、artifact owner、plasticity owner、neuron checkpoint/state consumer 各有具体来源。另一方面，这些实现与当前研究的四模态联合生成、F32 完整参数及递归 NDU 梯度之间仍需要明确的数值 producer/consumer 接线。

本批追加源读确认了一个可修的普通功能问题：LiveThread 已经取得或注册持久化 writer 后，部分初始化等待与 Core 并行启动等待尚未持有现成的 InitGuard。已准备两个精确 postimage 和正常回归设计；未运行项目，不能标作生产修复通过。

## 固定范围与证据

| 项目 | 本批事实 |
|---|---|
| 固定 commit | `9b849ab60cb26677831b3fcac409317093e9585e` |
| 固定 tree | `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` |
| 固定输入 | B43 NEXT_SCOPE Git `7dada6a0dd87124be018febfbc80b9d75c18c70f` |
| 新全文件 | 50 件，906,192 B，18,275 行 |
| 可见完整段 | 168 段；总显示 171 次 |
| 截断 | b44r053、054、153 均零信用；169、170、171 分别完整替代 |
| 语义类别 | 14 implementation、4 test/test-support、32 documentation |
| 正式 ROOT 前置 | B36：固定 1,793；DD25 snapshot 1,795 |
| 本批作者候选并集 | 固定 2,193；DD25 snapshot 2,193，均待 ROOT |
| 固定树尚未全读 | 10,443 路径 |
| 分类边界 | 继承 25 路径待原 classifier 合同核对，完整源码信用保留 |
| 新代码执行 | 项目/模型/测试/H/ref：全部 0 |

`SOURCE_READ_NOTES.json` 保存逐文件说明与完整范围；`COMPLETE_READ_LEDGER.json` 保存所有显示记录；`REJECTED_READ_HISTORY.json` 保留截断及精确替代。仅 fetch 不算语义阅读，文档也没有算作 Rust 实现。另有 22 个明确 context 显示范围，全部不增加新路径信用；它们用于确认 owner、caller 与提案。

B37–B44 尚未获得 ROOT 正式接收的部分保持候选。DD25 转移按已冻结四个 prompt 文件差异排除旧 blob 并保留此前正式新版本；没有向当前 7e606 HEAD 自动转移。B43 的正常 HEAD 观察仍为其原记录，本包没有冒充新 HEAD 检查。

## F44-01：普通初始化工作期间缺少现有清理 guard

证据链是 LocalThreadStore 的 Arc map 真正持有 recorder/writer lock；正常 discard 才移除 entry。LiveThread 不是唯一资源 owner，也没有通用 Drop 直接清理：

- inherited helper 成功 create 后等待 append/persist，直到返回前均未持有已有 InitGuard；
- resume(None) 成功注册 writer 后等待 history，再构造 Self；
- Core persistence future 已完成时返回 Option<LiveThread>，但所有并行初始化 join 完成后才创建 InitGuard。

Err 分支显式 cleanup 不能覆盖初始化 future 在正常等待期间被取消的情形。这里没有声称某次实际任务因此失败，没有运行旧行为复现，也没有改变 writer 资格。

最小 postimage 把现成 guard 提前到这些工作期间，并让 join 保存 guard 本身。原显式错误清理保持，不新增不明终态重试。它不承诺 Runtime 关闭时清理完成，也不把已有显式 error-cleanup 内部再次取消的边界自动算作闭合。

两文件候选：

- `codex-rs/thread-store/src/live_thread.rs`：post Git `366a060ab543ac7d2dfe610efc56d65f1fd42a6f`；
- `codex-rs/core/src/session/session.rs`：post Git `e0e6a04af83b56312bf7a09f955acb446e839ffc`。

完整差分、原/新 bytes/SHA、边界及普通回归设计分别在 `MINIMAL_FUNCTIONAL.patch`、`MINIMAL_POSTIMAGE_REPLACEMENTS.json`、`MINIMAL_REVIEW_ZH.md`、`GATE_AND_REGRESSION_ZH.md`。实际 test 源码实现/编译/原 just 门仍待 ROOT；可选 peer 当前未审，不能预填通过。

## 与主目标直接有关的进展

### NDU 已有 caller，但它当前评价哪一类对象必须说清

`cognitive_context_core.rs` 370 行调用 `plan_observed_context`。后者建立 read-context/abstain 两候选，把 verified-context-items 作为 utility、context-bytes 作为资源，最多 4 项、24 KiB；再通过 `planner_ndu.rs` 142–148 行真正调用 `evaluate_candidates_with_policy`。这是一条有作用的产品只读规划链。

它没有调用本研究的四 decoder、public-history partition、mean−Var/4 的 cubic inverse 或 fullθ VJP。未来应给该边界接入版本清楚的实际 NDU producer，不能用相同名称或一个 digest 代替数值对齐。

### 现有联合四输出与更大研究目标分开

B43 已证明每个研究叶保留完整四输出、初始即四模态、最多两次修订，joint quality 为 sum/8+min/2，fee 一次扣。B44 保留这一事实；不重复把动作分类概率当作“只有单输出”的证据。

还欠的是原始基础 encoder 是否执行/联合训练、显式资源状态与预算、跨模态语义一致性评价、共享参数下的可行集，以及研究完整参数到实际 cell backend 的 loader/forward/冷恢复一致性。fullθ 可以改变 output 与分组，因此不能沿用旧 fixed-catalog class upper 作为全类最优性证明。

### 学习与 neuron 运行时有具体承接点，也有明确断口

本批全文的 plasticity current implementation 承认 Agentd named producer 与长期 owner，但明确 control.engineering/selfiteration 非测试上游 coordinator 尚未接通。其 Q32 有界三因素参数提案不等于 F32 研究训练器。learning.artifacts 的 CellParameterBundle 是 owner-only source contract；其 tensor inventory/身份约束不能替代实际载入研究权重。

Neuron V1 durable Q24 state、V2 pure population kernel、Laya target backend 与当前研究 827123 F32 参数是不同 profile。稀疏 tick 资源目标不含模型 inference/training；共享权重不能使问题条件化 encoder 消失。所有这些具体连接在 `GOAL_CHAIN_UPDATE_ZH.md` 逐项给出 source pins。

## 其它观察与未下的结论

- recorder 的 I/O 错误恢复与 metadata backfill 的 completion 含义值得后续核合同。本批仅记可见控制流和失败计数，没有把尚未核实的 I/O 完成歧义写成已复现缺陷。
- CellParameterBundleV1 不在某一 global generated wire projection 中，不能单凭这一点断言没有实现；owner-only artifact 合同已明确存在。CellSplit planner/schema 同样需要区分 owner-local 提案与已注册外部 wire。
- `model_context`、rollout 与 thread-store 本批读到的内容是会话/响应/上下文重建，不是研究模型数值 weights 或 optimizer checkpoint。
- 本批没有调低任何阈值，没有重放 UNKNOWN 科学请求，也没有把 ROOT 后继运行的状态写成成功。

## 继续范围

B45 已固定剩余 thread-store 50 个 Rust 路径，909,186 B，下一 scope Git 见 DELIVERY。它将完整核 typed contract、历史读取/投影、fork、migration、writer lifecycle 与消费者。B44 的少量 context 阅读不冒充这些尚未全读文件的完整信用。

本包全部依靠普通 Git 不可变对象创建与全文回读保存；没有声称已经写入本地 Library 文件。ROOT 可以从 DELIVERY、AUTHOR_STATE_SNAPSHOT 和完整 pinmap 恢复。ROOT 尚未接受的覆盖、未编译的补丁和未执行的回归全部保持待办。
