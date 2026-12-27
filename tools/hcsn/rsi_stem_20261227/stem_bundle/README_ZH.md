# 同一 HCSN 主体的两个角色领域

本模块把已经完成权重编辑的两个角色制品合为一个共享基座文件：保留一份 `blocks.*`，分别保存价格观测的8维前端、worker请求的16维前端，以及各自的读出与归一化。构建前逐张量比较两个主体的形状、dtype和数值；任一差异都会拒绝打包。初始化主体对照不进入transfer bundle。

| 领域 | 保留的原始运行语义 | 状态边界 |
|---|---|---|
| `market_observation_v3` | 当前原始观测＋FP32预测增量；原drive／Value读出保持不变 | 调用者提供完整窗口，每次调用从冷状态开始 |
| `worker_execution_v1` | 原metadata归一化、Q24／BF16前端、完整latent的tanh／Q24读出、耗时log位置与条件非零退出概率 | 每次物理执行为独立的batch=1,time=1冷事件 |

`SharedStemBank` 的两份视图引用相同的 `ModuleList` 和参数对象，设备上的主体存储也共享；前端、头与单位保持独立。worker的两个读出读取同一次forward。不同领域输入仍各自执行一次主体；本模块不把不同历史合成同一个事件，也不引入跨领域动态状态。

## 来源与不变性

材料化器通过同一已打开文件描述符验证制品SHA再加载，比较两者的父模型源码、core配置、body精度和完整core权重。两个角色各自的训练／材料化阶段源码必须与其记录一致。生成文件保存原制品身份、完整tensor manifest和domain contract digest；加载后记录参数版本、配置与单位合同，普通运行中的修改会使后续调用拒绝。

原来的 `ResidualRuntime` 和 `WorkerCostRuntime` 实际推理方法负责前处理、读出精度与decoder；共享器不重新实现这些数值规则。原始完整制品仍保留，打包不改权重、不执行训练，也不产生新的质量或校准证据。Python内参数版本检查针对误修改，不能防止任意恶意Python代码。

## 使用

从当前目录运行 `bundle.py --help` 查看材料化所需的两个制品路径、SHA、源目录和新输出路径。源目录须按仓库中的 `rsi_stem_20261227` 布局保存冻结core、两个角色模块及本模块。

```python
from bundle import MARKET, WORKER, SharedStemBank, read_bound

payload, binding = read_bound(bundle_path, expected_sha256)
bank = SharedStemBank(payload, source_directory, device="cuda")
market_output = bank.infer(MARKET, raw_market_windows)
worker_output = bank.infer(WORKER, raw_worker_metadata)
```

`qualify_bundle.py` 分别加载原始两个运行器，对照共享后的12组输出、主体存储身份、forward计数与跨调用状态隔离。输入为固定数值fixture，结果用于数值等价检查，不进入训练、开发集选模或科学评价。`--synthetic` 还覆盖错主体、错domain、错phase来源、错制品摘要、归一化修改与代际内权重修改等拒绝路径。真实尺度使用 `--bundle` 和 `--bundle-sha256`，数值执行profile单独记录。

## 验收范围

已经完成的小模型独立CPU核验，以及各实际尺度的材料化／数值回执，位于 [shared_stem_bundle](../../../../research/hcsn_rsi_stem_20261227/shared_stem_bundle/)。文件存在且回执通过的尺度才计为完成。物理参数共享与跨角色学习收益分别验收；两个领域共享同一主体，不代表共同训练已经成功。持续stream的scope／generation／前处理profile仍需由原运行桥绑定，生产owner admission、journal与执行权限不由该包装器提供。
