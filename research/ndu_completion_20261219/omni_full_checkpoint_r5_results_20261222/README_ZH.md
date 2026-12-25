# Omni 完整 checkpoint 文本闭环 R5：依赖导入失败，资源已正常释放

固定来源：`b9d90b88604a647829929019f80349e41d744cd6`；科学 freeze `79f38778c221b7704f5b0e5816046d70ee11c68f1db4ed7784f1518f63a24869`。这是 R5 的保存结果投影，未重新执行模型、原生资格或回归。

## 实际终态

唯一 provider 作业 `8b7c4131-34fb-44ad-836d-9e5af8a66101` 的真实终态为 **failed / exit 1**，只提交一次；provider 区间约 149.951 秒。控制命令 H 的 exit 0 仅表示成功取得这一失败结果。子进程实际 wait 为 1，安装子进程 wait 为 0；两者均完成 ECHILD 收尾且没有意外后代。完整五件工件成功采回，随后正常 release 的真实 H exit 0、phase=released、release_attempts=1。

最早错误是 `funasr.metrics.common` 导入 `rapidfuzz.distance.Levenshtein` 时出现 `ModuleNotFoundError: No module named 'rapidfuzz'`。调用链由已保存原 traceback 给出，未用补跑推断。

## 此次确实完成与尚未到达的阶段

- 18 项 native 版本表已在大下载前完整保存；R5 实际 nvjitlink 为 13.5.79，符合官方 >=13.0.88,<14。R4 没有保存实际版本，仍保持未知。
- 完整官方 Torch wheel 及另外 34 个官方 wheel 已通过该运行的 SHA/RECORD 检查；记录了 `official_native_preimport_closed`。
- 25 项必需导入实际完成，包括 Torch、torch._C、TorchAudio、TorchVision 及部分 FunASR。该事实不等于后继 native ABI、完整音频前端或模型加载通过。
- 没有到达 native ABI 完成、checkpoint GET、READY 或文本生成阶段。原 summary 的 actual_requests 与 actual_backbone_forwards 均为 **null**，公开投影原样保留；不将缺省计数改成 0。另有已记录的 pre-ready frontend_calls=0、neural_calls_before_ready=0、optimizer_updates=0、text_records=0。
- 同线程一次性 posix_spawn 匹配、ldconfig 与 ffmpeg 初始化记录存在；policy violations 为空。来源/输入首末一致；journal 没有 I/O 错误或溢出。

## 已冻结有限回归

R5 的版本规则回归在正式作业前唯一执行成功：25 例，8 接受、17 拒绝，约 0.11433 秒；没有导入 Torch、执行 native/model 或下载 wheel。该回归仅检验版本规则与持久化边界，不能代替真实运行依赖检查。原结果逐字复制到 REGRESSION_RESULT.json。

## 原件范围与下一步

完整私有原包为 3,207,220 字节、176 个普通成员、逻辑合计 22,689,008 字节；两层原 manifest 与保存成员已逐字节复核。原包、原始 H 终态/双 EOF、原 traceback 与失败日志继续保留。公开索引仅移除账号、nonce、控制能力和私有绝对路径，没有改变科学结果。

R6 将独立修复必需依赖闭包并在大型运行库下载前保存完整检查表；本 R5 的 source、结果与失败不会改写，也不会用 R5 原键重跑。当前没有真实完整 checkpoint/三模态/四模态成功或质量收益声明。
