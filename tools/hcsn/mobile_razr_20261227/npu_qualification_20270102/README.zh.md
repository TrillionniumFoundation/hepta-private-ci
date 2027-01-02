# razr HCSN grouped6 数值资格最终证据包

本包记录 032 主 APK 下，由 HOST 编排、在 Android 普通 App UID 10481 的 instrumentation 中真实执行的 QNN 2.37 HTP 数值测试。它不是业务 App 操作验收，也没有部署 grouped6 到 034 生产 owner，没有验证 HMX，没有训练或宣称完成 foundation model。

## 已验证结果

old11 与 grouped6 各完成 1,344 个原参考事件。原比较器检查 595,392 个成对标量，bit 差异、容差违规、metadata 差异均为 0；两份 NUMERIC.f64 内容 SHA 完全相同。所有 graphExecute/profileFree 数量、普通 App/JNI 身份、原始截止时间及最终资源释放回执通过。每次事件的物理图调用从 11 次降到 6 次；含 affine/warmup 的全量图调用分别为 14,796 和 8,071。

本次单对观测 p50 从 34.207344 ms 降为 21.755625 ms，p95 从 34.337031 ms 降为 21.855208 ms；事件总时长从 45.982830186 s 降为 29.246521467 s。仅有一个顺序执行的 pair，不作统计稳定加速或硬件 HMX 使用声明。此实现仍是已固定的 scalar FP32 HTP/DSP 路径。

## 服务与安装兼容性

保留所有最初 false 记录：Android 16 安装命令末尾独立 '-' 被拒绝；第二次安装在 HOST 锁竞争时还未触发 Phone；最终仅删该参数并有界等待原锁的 r3 安装成功。最初 old11 smoke 的 native 数值与资源释放通过，外层因 Hepta 服务 crashed/unbound 失败，原 false 未被改写，也未重跑该 smoke。

随后一次恢复在设置写入前因 fresh 设置已不同而拒绝，仍是 false、零设置写入。实际 fresh 只剩 Moto 短别名，Hepta 已 missing/clear；下一次只添加原 Hepta 一次，保留当前 Moto 拼写/顺序并核实实际 Binder，恢复原 canonical 服务集合。原始重复 Moto 别名没有被写回，raw 字节与 canonical 集合的差异在独立 completed-leg 报告中明确记录。

旧 `dumpsys activity instrumentation` 在本机返回 Unknown command 但退出码 0，不能作为退出证明。最终入口使用完整 AM 完成回执和严格完整 ps 原 PID 缺席；后续三轮原数值逻辑不变，服务恢复不会吞掉数值失败。crashed/enabled 使用已经独立审阅的一次 remove/add 流程，missing/clear 使用原有受限单 add 流程。

## 包结构和复核边界

`MANIFEST.json` 将每个原始绝对路径映射到 `blobs/<sha256>`。内容寻址去重使两个相同的 4.8 MB NUMERIC.f64 只保存一份。`SUMMARY.json` 给出机器可读范围和结果，`ACTUAL-OLD11-GROUPED6-FULL.json` 是未修改的原比较器产物。所有 blob 保持原字节，包括最初失败和最终成功报告；原结果中的绝对路径没有被改写。

为控制体积，不复制 SDK、APK、vendor/custom DSP 库和不相关 census 原始转储。这些依赖仍由原始报告和 SOURCE-MANIFEST 的路径/尺寸/SHA 固定。包包含完整 full 数值 trace、NUMERIC、native/wrapper/AM、服务与原进程退出原始观察，足以审阅本次结论；不要将 032 的旧 main APK pin 或旧操作授权迁移到 034。

`phone_training_contract.py` 是 HOST ABI/真实监督证据入口。它拒绝把 GPU state64 与 leased state316 互换，拒绝无真实效果标签、跨 episode 伪造 heldout，以及在唯一 B1 episode、零独立 heldout 条件下进行完整权重编辑。这里没有拟合、没有伪造新任务 label，也没有完整 recurrent state 训练证据。
