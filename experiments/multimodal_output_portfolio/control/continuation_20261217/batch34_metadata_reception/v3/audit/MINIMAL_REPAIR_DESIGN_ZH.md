# B34 最小维护设计：仅静态，未应用/运行

## 范围

固定原件：codex-rs/model-provider/src/provider_effect.rs，Git e6edec8572740f88c16fd9f26427c58c0f8d1380。本设计不修改冻结源、不调用远程端点、不复现故障，也不把 normal fixture 当外部 provider 合同资格。

## F34-01：把接受大小上限落实到累计读取边界

现有 322–325 行先完整读取 body，之后接受长度不超过 65,536。后续隔离补丁应只修改这个 helper 的累计读取方式：用已有 response 的增量接口逐块读取，在追加前检查当前长度加新块长度是否超过原 65,536；超过或读取失败返回原 None。对长度加法用 checked_add 或等价有界比较，不在检测前扩容整段超限数据。

保留原请求 timeout、原无 redirect/request logging 选择、所有 attestation/intent/key/payload 条件、正常解析、原 typed dispatch 与 lookup 状态。不得增加 retry、发送新 effect、把 Unknown 转成功，或因本地缓冲修复自动改变 provider capabilities。当前 lookup 的 404/409/2xx 分支语义属于原外部合同，补丁不能顺手改写。正常工厂继续使用 Unsupported adapter。

普通功能回归用受控本地 body source，不访问第三方：空 body、正常 ACK 分成多个块、总长恰好上限、下一块将超过上限、读取中断。检查正常输入和此前一致，超限或中断仍落原保守结果；检查停止累计后不继续扩大 owned buffer。测试只证明本地接受/资源合同，不声称 transport 内部每个瞬时分配均不超过 65,536，更不宣称 physical exactly-once。

本轮没有生成或执行网络载荷/攻击流程。是否部署、真实端点是否 qualified，仍需 ROOT 的独立正常流程和原门回执。

## F34-02：澄清 timeout 下界，避免隐形兼容变化

现有 predicate 是正 duration 且不超过 300 秒，错误文字却写 1ms。优先兼容方案是只把错误说明改成准确的正 duration 范围，并补充文档；不改变现有可接受配置的 bytes，也不要求重新计算已绑定合同。若另有“至少 1ms”的产品要求，应列成显式合同收紧，核迁移和外部声明，不能夹带在文案修复里。

窄单元回归可覆盖零、正亚毫秒、1ms、300s 和超过 300s 的正常类型边界；采用哪种语义，断言必须和声明一致。此项尚未选定生产变更、未写 patch、未执行测试。

模块开头说明也应与正文一致：默认 failclosed，加上经显式构造的 attested HTTP adapter；仍不声称默认 Responses/Bedrock 已有 occurrence/status 合同。

## 原门和实施前提

项目 AGENTS 要求 Rust gate 使用 just test，格式门用 just fmt；若最终改变依赖，按原仓库要求执行 root just bazel-lock-update 并包含 MODULE.bazel.lock。本设计预计只需现有依赖，但没有实际构建结论。具体原 crate gate 由 ROOT 在独立工作副本核 Cargo/justfile 后执行，不直接运行 cargo test，不改变 deadline/retry/skip，不修改共享候选。

这两项是维护提案，不是全模态 NDU 数值训练 blocker 已闭合。真实 encoder、forward、梯度、权重与冷加载消费链需另有源与运行证据。
