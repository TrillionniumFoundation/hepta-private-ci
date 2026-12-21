# 原生 probe 已实际执行：复用固定 artifact，未新构建

本目录保留对上一轮冻结 probe 的真实 HIA 执行证据。运行平台为 Linux x86_64，通过 ctypes 调用归档中已构建共享库的六字 ABI `f0`；每一步的后续状态来自**实际原生输出**，Python 只负责打包、比对和记录，没有用 oracle 代替数值更新。

实际执行 **86 次 native 调用、344 次二维块更新、688 个坐标输出**。diag_be、rot_be 各 43 步，每步 4 块；全部与冻结整数 oracle 一致。所有 source/workspace 字节及三组各 16 字节前后 guards 保持不变。输出区独立分配并以固定哨兵初始化，六字指针/长度参数使用不重叠的存活缓冲区；返回值作为 u64 观察，逐次确认为零扩展的 32 字节结果。

调用前核验归档、BUILD_RESULT、16 份当前及归档源码快照、编译输入、对象文件、共享库和 ELF/导出 ABI。复用的库 SHA256 为 `d3147671163fc34e17f01646d11fc86b1c4702577c0654951e647fa52ef5d9e3`，原编译器 revision 为 `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`。库只提取到当前 session scratch 的临时目录，调用后删除；本目录没有复制或提交 `.so`、`.o` 或编译器二进制。

- [RESULT.json](evidence_v1/RESULT.json)：实际计数、平台、状态链末端和证据范围。
- [ORIGIN_VERIFICATION.json](evidence_v1/ORIGIN_VERIFICATION.json)：来源核验。
- [NATIVE_TRACE.jsonl](evidence_v1/NATIVE_TRACE.jsonl)：172 个逐次 before/after 帧，含三个 buffer 的完整字节、guards、实际状态和 elapsed ns。
- [ELF_METADATA.txt](evidence_v1/ELF_METADATA.txt)：实际加载库的 ELF header 与动态导出信息。
- [NATIVE_PROTOCOL.json](NATIVE_PROTOCOL.json)：调用前固定的身份和范围。

86 次 FFI 调用内计时合计为 393912 ns；这个数字不包含来源验证、加载、打包和日志，不能作为端到端性能评估。

复现时必须使用新的输出目录，原始证据不能覆盖：

```bash
python run_native_probe.py --scratch-root /workspace/scratch/82501886f443 --output evidence_reproduction
```

本证据闭合这 86 个合法输入的真实原生执行及 oracle 一致性。它不扩展为所有输入的测试、不改变旧构建的身份，也不把 host matched-q 或后续事件 G 校准方法升级成已经实现的原生方法。
