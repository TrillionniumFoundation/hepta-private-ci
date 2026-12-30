# R368：实际原生字段采集

正常 HeptaRuntime / Colab CPU600 任务已完成一次新的原生 PhaseFields 构造器采集，并通过独立保存数据核验。105 个 binary64 字段全部有十六进制值和 u64 位模式；124 项核验全部通过，其中 3 项是源级调用收据核验。

Root 完整读回 12 个原始产物与日志，重新以 big-endian binary64 位打包核对 105 个字段，并验证 88 字节物理头、构建二进制、采集包装器及正常收集结果。状态 COLLECTED，compute_succeeded=true，资源 released。

- 实际快照：5784 字节，SHA256 `8b59b936dec9aa510584f9aa5d267ae8233c1c865345f8016cde83bbee6ac209`。
- 原始保存核验：13327 字节，SHA256 `066b1e3efc3658d6d088598c969db8bd0f05be14e40fcb0b6390cd66eff7dc93`。
- 构建二进制：1301424 字节，SHA256 `ff97e2cca665883f9a3a0a1309874c97b2c810e0dc026af2f6672e6bd2c36316`。
- 正常任务：`ce491a40-5621-4c25-90f4-4c1ff6a2e205`。
- 请求：`ndu-native-field-capture-r368-282018-colab-v1`。

这是新的、已固定的原生构造器实例，供固定系数实数图的后续整段界使用。早先已释放的原生二阶 jet 运行没有保存字段，不能声称本快照恢复了那次实例或已证明其逐位相同。捕获和保存核验没有执行模型 forward、导数或训练。

捕获字段本身并不提供 native 浮点/libm 误差界；后继固定系数实数图与实际 binary64 运行的差距仍须单独处理。
