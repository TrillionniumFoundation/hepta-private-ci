# 350 旧版四库控制与消费证据

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > bazel234control.zip
echo "b6cfeb4df2437778add42fe6b8e7a38e78ed345c19145160359ebfb940c985f5  bazel234control.zip" | sha256sum -c -
~~~

# #234 的四库与独立消费者对照

该包仅覆盖私仓 ae5a0712d85bf8083d50e0dcfcf1ea4d383d9db9、树 a1d2eb92e5bf3c27d5fc936ae40a6d84cb323ec6。任何 #299 或 #325 结论均需独立证据。

## 离线复核

在全新目录解压后执行 `python3 -IBO validate.py`。使用带 lzma 的 Python 3.11 或以上标准库，复核清单并在普通、优化两种模式下独立重算 verified.json。运行时不要把额外文件放进该目录。保留的构建脚本用于考察来源，运行离线复核不需要执行这些脚本或联网。

[已验证] 绑定双锁、Bazel 目标、事件顺序、4 次主产物同步留存、最终回读和归档目录。原生 14,135 个动作，其中 11,177 个 processwrapper-sandbox 和 2,958 个 internal，缓存命中 0。4 个主库为 Fleet、Neuron、Agentd、Infer Worker Host。留存清单 1,024 件共 3,512,575,228 字节，13 个选定归档共 221 个成员。4 条 Bazel 告警及 4 条 Rust 诊断分别计数。时间见 verified.json 内 UTC。

[已验证] 独立消费者链接同一套 13 个直接依赖，Rust 1.96.0，单核低优先级。两次保存、四次读取，另一个进程再次反序读取四次。离线程序重算标识、快照文本、16 行分配和首轮 48 行输出，并逐一核对复读摘要。此处消费者仅验证保存、恢复与未决状态。

[未解决 / 纯概念] 本包不证明普通 Hepta 服务发起真实请求、模型采用、发往工作节点、撤销、独立运营域或生产就绪。未运行 Bazel unit tests。归档含回执、清单、压缩索引、摘录与夹具，不含数 GB 编译产物或完整原始 BEP。离线校验不能重新执行被测二进制，也不能独立见证主机来源。原始回读由 HeptaRuntime ROG 执行。

## 复核过程中保留的失败

- typed.py 直接比较脱敏前后参数。typed_b.py 补入原始记录与路径替换的对照后，仍把 Rust 诊断数当成零。typed_c.py 对照 envelope-234.json、warnings-234.json 与实际端点。
- trace.py 在 save1 也预期分配行。trace_b.py 按夹具仅在 save0 检查 16 行，其他 5 个阶段逐行核对各自输出。
- 上述是离线复核器自身错误。五个原始失败或修正回执、对应版本和独立裁决均保留。构建主程序与原始结果不随复核器修订。

包内 selected299.json 仅作为跨版本树索引，consumer.py 对此对照使用 prev。完整源与动作映射由 bazel299proof.zip 提供。
