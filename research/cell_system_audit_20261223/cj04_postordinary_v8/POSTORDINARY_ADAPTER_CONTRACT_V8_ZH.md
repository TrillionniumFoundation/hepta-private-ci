# CJ04 V8 后置阶段最小适配合同

本修订只接纳真实完成的 V7 分段 ordinary 结果。原 V5/V6 cancelled -15、V6 缺少 RESULT 的事实保持；绝不向原目录补造成功。旧 V7 请求、16 个 helper、36 个 Rust/Bazel 候选、95 个 guard、11137 文件身份及已执行阶段均不修改。新 ordinary/full 结果仍须原阶段确认，不因本合同预先算通过。

## 原生前提

新 helper 读取当前阶段的 root GO 中 ordinary_predecessor，核对精确 ordinary-v7-full/RESULT、原 request/started/exit/exit.witness；job/nonce/argv/cwd/request digest/InvocationID 必须对应，outer 0、非取消、非超时、输出完整可持久。它再次核对原 5+2+5 目标、full 结果、实际 native SKIP、完整 stage artifact identities，以及原 SESSION 的已完成预算采样和两次取消成本原件。原 V7 request 90984 B / 97a14617... 被独立固定。没有恢复、替代或重新运行任何已通过目标。

普通资格 7200s 是旧两次实际占用 + V7 起点至最终 full 的连续区间，包含阶段等待。后置 native 仍沿原单独 600s / 4GiB / CPU100 / nice5；finalize 7200s / 8GiB / CPU200；collection 600s / 2GiB / CPU100。此处不延长或重置 ordinary 原截止，也不把这些工程预算说成产品任务 deadline。

native 的原 ignored test、四个 Reader forward、计划 16 次旧 MEM f0、两个 ABI、库/桥 SHA、原 artifact-only checker、0 retry 均保持。需要 root 独立 native GO；截至本冻结，16 是计划值，不能当实测。成功路径仍为真实 CAS→Reader→Sparse→MEM→已存在消费者，scorer/signer 为明确研究 fixture，不证明独立任务收益。

## 收尾与取证

finalize 只把旧 literal ordinary-resume-v6 门替换为上述 V7 真实确认，其他 scoped fix/fmt、差分/原件保留边界保持；需要独立 root GO。格式后不重跑测试。最终源码与 tested 字节分别标识。

collection 使用新 create-only delivery-v8。模式 complete 必须同时有 prepare、V7 full、native、finalize PASS，并验证最终 source inventory。两个取消的 task-local diagnosis/完整 runtime 原件保持归档；V7 计划、session、launch/交接侧文件也保留。旧已发布 cancellation archive 原字节保持原处并钉 SHA，不递归复制自己的多个分片。

root collection GO 提供五个已终态 stage 的完整 result 与四 runtime pins。collector 核 stage/request/argv/nonce/witness、终态完整性及归属本 task，归档其原 runtime 目录。它不读取其他任务，不推断取消发起者，也不会把打包当科学执行。complete 时五项必须唯一且 outer 0；partial 可保留实际非零/未知范围，但不能输出完成结论。旧大 CLI 留原路径，仅保留同源 fixture 身份。

## 文件与执行边界

新增四个执行 helper：confirmed_phased_ordinary_v8.py、run_native_after_phased_v8.py、run_finalize_after_phased_v8.py、collect_evidence_after_phased_v8.py。原 helper 原件全部保持。新增 EXECUTION_REQUEST_POSTORDINARY_V8.json 仅增加身份/适配字段与 runner pins；原环境、profile/features、原生计划、资源/锁/源码不变。

首次 native、fix/fmt 与 collection 各自仍需 exact root GO；本次 source seal 只做 AST 和文件 bytes/SHA 检查，不 import 候选、不调用 Cargo/Reader/VM/f0。没有新的数据或训练。
