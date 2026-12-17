# R20/R21 原生选择器：实际执行与原件恢复

## 运行身份与结果

源提交：fd4a4932395b737f07a9dd18195dc73a2b70036c。
GitHub Actions run50179761732/job154749239452/attempt1，于2026-12-17 23:22 UTC完成success。
此前run50176610830的原空加载环境检查失败保留在相邻目录；这次只清空native step的LD_LIBRARY_PATH/LD_PRELOAD，检查本身、病例与资源不变。

两个冻结170-operation HIA程序实际经过汇编解析、独立Core对应检查、直接x86-64机器码生成、GNU ld共享链接、ELF身份检查、ctypes调用和真实VM执行。
每个赔率415例：380有效、35无效、12显式ratio ties；合计830 native和830 VM返回。
父控制器另检查15个宿主类型/范围拒绝。完整830行原case_results.jsonl均已恢复；root逐行核对native_word、VM result与oracle packed相同，172 VM ticks全部相同。
原invalid u64数字保留原JSONL字节，不经JavaScript重新序列化。旧有效packed范围小于2^35；新rational布局使用另一套字符串wire，不能与此证据混用。

实际parent全阶段6.054328369秒，child阶段5.97627827秒；
观察CPU总和5.876518秒，reaped child最大RSS30908416字节，parent25296896字节。
单核affinity[0]、nice15、RLIMIT_AS256MiB、CPU20/21秒、CORE0、FSIZE8MiB。
唯一child已reap、进程组不存在；无自动重试。原whole60秒与cleanup2秒保持。
两个函数frame均1520字节，两个ELF各17816字节。
R20 ELF SHA256为048396933d5177424bf4af9816cad32cb61f2f016bc37cf3a951d3306d31f01f；
R21为710754402bc5f153a41d00c70fb347679b2f25919c99569a8e72cf38c2a2850c。
这些ELF身份来自原运行报告；root本次恢复范围未包含二进制ELF本体。

## 原始证据与格式检查

五件完整原文件共847128字节通过原job日志中的BEGIN/CHUNK/END取回。
每件两端envelope、分块顺序、块数、总字节、SHA256与Git blob均独立核对；没有重运行验证。
完整原job.log另保留，格式回执实际执行just1.51.0 fmt --base c85957819d29c603f648b896ab8315a0bb8a03f1及git diff --exit-code。
该格式结果覆盖fd4a4932，实验Python不在仓库formatter所有权范围；不把它转记到后续源码。

原artifact17175127765共985340字节、127-file上传，API与原上传日志共同给出SHA256：
32796687ef0c392478f053ea8c582dc88766842a99a2fe00b813345c56f0fac0。
root未下载完整ZIP，不能把本目录五件原件称作全部127件。其余文件仍以原artifact为来源。

## 已关闭的范围

此有限病例中的HIA→直接机器码→实际返回路径、VM一致性和精确oracle一致性通过。
编译器build报告中的native_emitted_not_executed记录生成阶段；随后的verification/case_results记录实际调用阶段，两者不可互相替代。
此运行未证明全u64输入的机器码精化、SafeCore64范围扩展、自举编译器、Runtime部署、张量/GPU执行、任何模型训练或自然多模态质量。
局部整数选择器能支持NDU控制，不等于全局最优训练已实现。
