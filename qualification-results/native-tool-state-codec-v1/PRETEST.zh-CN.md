# 完整公开 prior codec：PRETEST

本阶段只验证完整公开状态的字段、来源关联、身份和字节格式，不宣称独立重算或原生采用。旧 v2 与新 v3 状态显式区分；迁移仅允许删去既有十文件身份中的三个新增文件，原七文件与 runtime 保持完全相同。

完整 Artifact、所有原始 public body、窗口、context、support、quarantine 和失败记录均通过封闭字段与公开词汇检查。任意 private_owner 等字段不能借 prior 到 child；相同 source ID 的不同完整字节继续保留。旧 derived 的合法整数统计可以通过数据 codec，实际固定 child 必须再完整重算并拒绝不一致，不能把这个 codec 当语义证明。

复用旧三冷进程原件的第二份 Artifact，22,265 B，SHA f16c44fec0c5e3e29f904ed36f866059b0824e384dcab36b48d087082bf35cae。它来自已封存 execution-v1-full.tar.gz（SHA d589c50c5f464fb38701d6262c4f10f95af72db466dc29c55c0666c953dcbb03）的 artifacts/ARTIFACT-worker-02.json，本次没有重跑 child、工具、模型或 cohort。

修正 Tool transport 的请求解析上限：使用原 RawObject 的唯一键反序列化，并保持 Tool 的 6 MiB 显式界；count 仍调用原 4 MiB parse，不改变旧协议。

新增四项 Rust 测试覆盖原 v2/v3 完整原件、深层私有字段与支持事实改写、来源删改/重排/重复 JSON 键、以及数据 codec 与真正重算的边界。本地缺 Rust 编译器，当前为 PRETEST；由根端按 just test 执行实际 gate 后 just fmt，未将未执行测试写为通过。
