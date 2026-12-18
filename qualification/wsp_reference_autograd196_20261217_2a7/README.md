# Hepta 196 参数真实 autograd 对照：执行前冻结

本包将同一 improved reference 上的 147 个 Q 参数和 49 个 Belief 参数交给真实 PyTorch autograd。它优化原始 sigmoid 六动作 score 的 fixed-witness 安全约束；不读取 v2 的最终解或 QCQP 的 C/k 系数，也不将凸求解器迭代称为完整网络训练。core、W1/b1 固定，W1 charges 列删除与 v2 相同。

输入为已经暴露的 33 个设计世界、13,452 个状态、8,202 个 hidden+mask 组。单个确定性参考初始化，8×256 full-batch Adam，固定 lr=.001 与 rho 序列；只取 2048 步终点。每64步记录轨迹，参数快照为0/256/2048。没有测试选择、重启、新世界或新的随机数。

训练进程的冻结代码通过角色受限读取器只解析4个 train 文件；这是源代码和读取日志约束，不是 OS 沙箱。整包 SHA256 传输绑定允许在训练前读取所有输入的字节以核验身份。evaluation-only 的 v2 参数在 BP 完整候选和 endpoint hash 冻结后才被验证进程解析。

后继验证以同一运行环境的原始 NumPy Actor 运行 reference、v2、BP：40,356 次 Actor、198 次完整精确 Fraction DP、80,712 次状态更新。保存每个原始输出与全部状态值。最终共享门禁检查参数范围、真实 first-argmax safe-set 和全部两 law 状态值不退步；拒绝时保留 raw 失败结果并将 gated checkpoint 回滚为 reference 原字节。另报告原 Actor 的 fixed-witness 违约数与 exact 最大违约，避免把“另一个 safe 动作获胜”与“同一 fixed-witness 非线性条件已满足”混为一谈。

BP 的原始非线性可行域可比 v2 保守 QCQP 更宽，二者范数差不能解释为对同一凸问题的最优 gap。全为已有设计集；没有新增泛化、F32 部署、完整 backbone 重训或真实交易收益结论。

## 执行

完整协议 SHA256：`50ad7b9acbf11fd75991d9d96f9c763075980817419ce3e0745a36a1ccc3c465`。

依赖 Python、NumPy、PyTorch、threadpoolctl；需要 Linux CPU 的 F64/round-to-nearest。六个 BLAS/OpenMP 线程变量在导入前固定为1，Torch同为单线程和确定性算法。实际软件版本和运行环境必须保全。

```bash
python source/run_once.py --root /absolute/path/to/package --protocol-sha256 50ad7b9acbf11fd75991d9d96f9c763075980817419ce3e0745a36a1ccc3c465
```

每包只能有一次 output 目录 claim。训练180秒、完整科学步骤300秒上限；失败不改配置、不续跑、不替换为中间最优快照。依赖或输入身份检查失败不得冒充科学执行成功。

## 资源与发布

优先使用 HeptaRuntime Colab/Kaggle。父任务已经成功执行另一80run Colab对照，但已安装 Colab router v13 不支持 private-input-manifest，source 上限262,144B；本实验75个私有输入总6,413,235B。若无受支持的私有传输路径，使用父任务已授权的本地/desktop固定CPU，并记录上述入场限制。

公共冻结只含源码、协议与哈希manifest。75个私有 checkpoint/design 输入以及后续完整原始结果不可上传公开 Git/URL。源代码发布与私有执行包分开。本 README 记录冻结时状态：尚未执行训练、solver、Actor或新测试。
