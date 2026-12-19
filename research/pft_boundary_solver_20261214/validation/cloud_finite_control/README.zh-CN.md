# 有限参数控制：Colab 实际结果与完整收集

科学请求 `pft-finite-control-colab-cpu-20261214-27970-v1` 已正式 **COLLECTED**，adapter `295fdf3b-f11a-40a0-aa07-6afed645b505` 的已拥有 runtime 已由原身份释放。新鲜 evaluate 与 plan 绑定 Colab qiqian CPU；此次没有私有输入附件，也没有使用先前被 Kaggle 拒绝的数据集。

原科学 worker 65,661 bytes / `2b484ee6…` 完整嵌入 93,657 bytes / `5a3702dd…` 运输外层。只读 PATH 查询显示这次 Colab 的 rustc 和 cargo 均不在 PATH；没有运行或安装 toolchain，不把这一观测扩大为系统任何路径上均不存在。

## 结果范围

全部 6 个固定有限参数模型通过，共枚举 27810 条有限路径，核对 1677 个消息 packet、2236 条瞬时边、175 个零因子情况；10 个固定拒绝项按协议拒绝。它们是同一类小模型的枚举与代数一致性检查，不能作为 LLM 训练样本数、恢复唯一大模型权重或分布式加速结果。

云结果的所有科学字段、反例、拒绝原因、source hashes 与 `results.first.json` 完全相同；比较只排除了顶层 execution 和每个 case 的 elapsed_seconds。没有重跑数学或改阈值来构造一致性。`READBACK.json` 的 13 个本轮核对项全部通过，theory agent 另有 20 项独立 readback。

## 原字节交付

3 个 provider 主要产物完整取回。ZIP 为 119,440 bytes，SHA256 `9b6c8f987306fbb20a0e4147781a6d43e7e0b1d3008fb55075b2e8b467a3b1e3`，18 个成员均按逐文件 bytes/SHA 验证。内层原 6 产物全部存在，包括空 stderr；6 个冻结源既在内层 ZIP 中，也与本地原件逐字节相同。云原结果是 31,119 bytes，SHA256 `36757f68b9d137430fada0d651a7d89c60bcab945727ded7f80557ea00c7ad86`。

`outputs/` 保留 provider artifacts 和完整 stdout/stderr；`extracted/finite_control/` 保留全部展开原件；`controller/` 保存计划、首次 execute 前 inspect、execute、inspect、collect 原 stdout/stderr 与计时。首控制脚本在错误的旧 provider 身份断言处失败（无 stdout、未调用 execute），记录保留在 `CONTROLLER_RECOVERY.json`；正确控制脚本先用官方 inspect 核到同一原科学请求 PLANNED/effects={}，再执行首次实际计算。没有重派科学身份或隐藏原控制失败。

execute 控制命令历时 70.924 秒，inspect 5.344 秒，collect 23.170 秒。外层记录的科学子进程历时约 3.091 秒，原内层还保存自己的计时。这些控制与微型资格时间不能替代训练吞吐或 WAN 性能测量。
