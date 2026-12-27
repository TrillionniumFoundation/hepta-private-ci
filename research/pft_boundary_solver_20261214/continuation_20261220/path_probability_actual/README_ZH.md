# 完整路径概率约束的真实模型验证入口

此目录实现已注册 `PROTOCOL.json`：三个固定案例，目标整条路径概率严格不小于 .95；继承已固定 H/P，不重新拟合；仅对总路径概率最小能量方案进行真实模型安装。两个等概率参考仅作 F64 数值比较。

本次源码审查新增一处必要检查：求解器接受之后，独立的原坐标完整词表概率或保护复核仍可否决安装。模型路径完整核对所有 head F32 字，包括不可写行；实际目标教师路径、greedy、保护和观察均重新前向；每次退出恢复全部命名参数和缓冲区。求解拒绝或独立检查失败不导入模型，不事后加概率 buffer、不自动重试或替换案例。

`test_actual_runner.py` 的 14 项模拟检查已通过，完整结果见 `MOCK_REVIEW_V2.json` 和远端回执。模拟检查没有读取真实候选 NPZ、没有加载实际模型，不能替代科学实验。

执行前仍须在固定环境核对全部源文件、已注册输入与 checkpoint 的字节身份，生成并发布 `SOURCE_FREEZE.json`；然后由外部控制器一次调度一个固定案例。源码提交时没有声明三个科学案例已经完成。运行版本、输入身份与 F32 接受条件不得为了资源可用而静默变更。

独立模拟复核可在依赖齐备的 checkout 中执行：

```sh
python test_actual_runner.py
```

正式执行使用 `execute_registered.py --model <pinned-local-checkpoint> --output <fresh-case-directory> --case-id case_01 --source-commit <published-freeze-commit>`。案例必须按已注册顺序单独调度；此入口不排队、不重试、不持续占用资源。
