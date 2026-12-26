# V83 描述器形状接合修复审阅

## 本次改动

固定基底仍为 HeptaRuntime `588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1` / tree `4296da4b33b9e0b3c737d1c643cb73d63908d549`。14 件 overlay 中仅两件变化：

1. `weight_tensor_cohort3072_v1.rs`：把请求 `Vec<u64>` 编码为正式描述器使用的规范 `Vec<String>`，保留全数组严格比较；生产改动不含其他路径。
2. `weight_artifact_cohort3072_v1_tests.rs`：修正旧手写 report 的 shape 格式，追加四项真实 descriptor→prepare 集成检查。

其余 12 件 overlay，包括 V81 审计名称修复、旧 1024 API、3072 累计限制、存储预算、owner fence、锁、发布、status 与 restore，逐字继承。没有放宽 JSON 解析或删除任何 shape 检查。

## 有限资格范围

只选择 `mcp::weight_artifact::cohort3072_v1::tests::` 的 16 个精确测试名称：受影响的原 12 项加新增 4 项。四项分别覆盖真实 F32 3072 描述器接合、维度顺序与秩、规范十进制字符串拒绝边界、旧 1024 与新 3072 上限。修正旧 fixture 后，相关旧预算/重复索引/累计预算/quality gate 等测试一并复核，目的在于检查这次接合改动的实际边界。

新增检查只读取它们自己创建的小型合成 safetensors。实际 `inspect_tensor_descriptor` 保留 parser、header、extent 和 probe 校验；在 test build 中使用既有 `cfg(test)` 进程内 parser 路径。因此不把本轮测试称作生产 worker 进程、native patch 或 restore 的实际成功。

V81 的六项审计测试原结果和 stdout 作为独立历史输入固定并检查 SHA，本次不重跑。V77 的原 12 项结果以及 V80、V82 两次原失败结果分别保留。V82 patch audit 的 `unknown` 原值不变，原请求不重放。

## 构建与来源

新隔离根为 `/tmp/wsp0b80-runtime-admission-20261221-v1/cohort3072_descriptor_shape_wsp601614_v83`。先执行 create-only source stage，确认 17 件 ZIP 成员逐字读回和旧配置不变；后续构建需根节点授权。

构建维持原 2 CPU、8 GiB、nice 15、3900 秒上限；启动前要求实际可用内存不少于 10 GiB、磁盘不少于 12 GiB。使用固定编译器、固定 Cargo.lock、`--locked --offline`、独立 target；不写旧 build cache，不增加 Cargo 网络下载。Git 只获取同一固定 commit。84 件非 src 编译期 include 原输入和 sparse 清单不变；新增固定 parser 本体 SHA，实际 base pins 为 16 件。

`SOURCE_STAGE_REQUEST.json` 和 `BUILD_REQUEST.json` 是具体请求，`BUILD_PROTOCOL_FROZEN.json` 绑定所有来源、历史证据、16 个测试名、预算及 driver SHA。`SOURCE_STAGE_BUNDLE.zip` 含 14 overlay、driver、协议和索引共 17 件。`SOURCE_STAGE_FROZEN.py` 内嵌 ZIP 与请求 stdin 均逐字核验。

构建不启动 runtime server，不调用 native 参数工具、HIA、模型或科学 solver，不安装或替换旧二进制、配置或指针。原 V82 已终止；本轮是独立源码修复资格提案。成功构建后再冻结新的生命周期，保持 V80、V82 失败身份及全部费用。

## 审阅顺序

先读两件 Rust diff 与新增四项完整测试，再读 `BUILD_DRIVER_FROM_V81.diff`、完整 driver、协议 diff、source-stage 去除 payload 的控制差异及两个具体请求。`READY_FOR_ROOT_REVIEW.json` 给出冻结 pins；`FREEZE_BYTE_VERIFICATION.json` 记录本地逐字验证，不冒称 Rust 编译或测试已执行。
