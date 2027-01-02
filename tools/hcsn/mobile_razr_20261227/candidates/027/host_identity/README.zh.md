# 027 HOST 权重与原生参数绑定

该目录把真实签名 026 APK 中的 stem/readout、原 Java 解析器与原 C 参数连接起来。完整准备工具要求精确 APK 和构建依赖哈希，比较 39,368 个 F32 参数、56 个图辅助零 bias，以及 36 个配置和记忆 F64 值，再调用原有受约束的 readout 编辑器。

编辑结果改变 phone head 后，必须生成新的原生参数、图和运行身份。当前完整准备流程在原图生成器尚未绑定时返回退出码 4，并保留候选输入供后续实现；此状态不会触发模型采用。

`run_host_components_from_checkout.py` 将固定源复制到独占临时目录，实际编译 C 常量导出器，再执行组件测试。测试中的特征、标签和位变更是明确的合成夹具。`reproduce_original_phone_stem.py` 使用原发布提交和未修改的 exporter 重现手机 stem，要求真实运行身份与最终二进制哈希匹配。

GitHub HOST 工作流保存原始结果。Android SDK 编译、App UID 上的 NPU 推理、真实业务结果、权重采用及冷启动后的任务收益仍各自需要后续验证。
