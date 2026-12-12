# 一条实测特征的原生共享与错配拒绝

这里验证固定输入、固定输出如何经过真实 Rust `SharedEncoderOwnerV1` 的校验及分发。**模型只在同级 `encoder_preinstalled_cpu_v5/` 包中的 CPU 作业前向过一次。** 本包驱动为测试专用，接受那条固定请求至多一次，不能编码新输入。没有模型训练、生产驱动、外部工具执行、用户轨迹或任务效用样本。

## 观察结果

1. 对原始 739 B 输入使用 Rust 的 `decode_objective_function_v1` 验证协议编码。核验字节原摘要和 byte×65536 的 Q24 输入摘要，重算 CPU 原始隐状态所对应的 1024 个量化值的特征摘要。两名指定 Cell 取得指针和长度相同的不可变切片；未指定的第三个 Cell 无法取值；已经消费过的单次请求被拒绝。这里验证的是共享分发，没有执行 CellHead。
2. 将固定正文中的证据来源改成另一个有效字段值，并重算新输入摘要。新请求身份、不同编码器、代次变化或这种自洽的正文替换都被拒绝，没有接受任何新向量。
3. 通过仓库固定合成的 AuthBus 请求、Agentd 的真实签名校验和 RunStart 归档以及测试 Memory 的 Replay 许可，取得另一份规范 ObjectiveFunction 正文。即使用第一项的 request_id，`encode_json_body_for_cells` 到达驱动后也会因输入不同被拒绝。前后重新读取同一观察。第二份正文只作后续独立资格输入，未绑定第一项的输出。

第二份合成正文来自基线 `codex-rs/hepta-agentd/src/objective_input_tests.rs:46–173` 的固定数据及既有 `FeatureFixture::new(0)`。原 `hepta-objective/src/objective_function_v1.rs:294–300` 将 admission.intent_digest 写作 requestDigest。它不是用户数据。编译后 2,576 B，SHA-256 `8b3e8c8228263c0281cfdd2b76b0dac2e4234c776ed747c83c14e394d2be2159`。完整观察和授权绑定属于这一具体测试进程，后续即使正文相同也必须重新验证来源，不能继承测试授权。

## 复核方式

使用精确 3ffe 基线和 `evidence/SOURCE_INPUT.json` 中固定的集成依赖，已有 41 份研究文件用作护栏。三个新目标只涉及测试代码。上游测试模块来自同级 `objective_json_feature_producer/source/`。二选一应用 `PRETEST.patch` 或 `FORMATTED.patch`，两份补丁在相同前置文件上分别检查并逐字节核对。此处的两份 Cargo.toml 只为保存原格式化上下文；不是完整独立工作区。

```sh
just test -p codex-hepta-agentd --lib --success-output immediate -E 'test(objective_qwen_v5_)'
just fix -p codex-hepta-agentd --lib
just fmt
```

Linux 构建作业 `1a25f13e6e4-10ced-2363` 以 0 退出。Nextest `80670bdd-9f7a-473f-aedf-8c39f1a33530`：3 通过、286 跳过，测试运行 1.269 s；含编译的命令用时 89.280 s。限定 fix 用时 81.816 s，fmt 14.356 s，两者退出 0。三个目标文件在 fix 前后一致；fmt 只改两份新增文件，未再运行测试。两份无关原树文件的变化单独留痕并还原，既有护栏均满足。

完整原始归档 `qwen-owner-v5-originals.tar.xz` 44,716 B，SHA-256 `c249f3f091904aa912bafe598da3010217474f3734c56c4103be418ce1feb307`。原始输入、修复后、格式化后三组内容见 `evidence/`。执行中读取单件和一次远端状态失败的记录也保留；最终按同一作业成功回收完整归档。工作目录生成脚本见 `assembly/`，依赖同一研究工作目录布局。
