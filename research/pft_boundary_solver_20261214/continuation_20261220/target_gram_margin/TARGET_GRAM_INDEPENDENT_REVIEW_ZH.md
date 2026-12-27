# 目标空间 Gram：最终独立预执行审阅

当前比较器通过有针对性的预执行审阅，可由 root 冻结完整源码、输入和 checkpoint 身份、发布源 commit 后，再执行唯一一次十案例离线比较。本次没有读取真实候选 NPZ 数组或 checkpoint 头数值，没有模型 forward，也没有物理 owner 执行。

root 与作者已审阅数学核心及其 9 项合成测试。本次按委派集中于输入绑定、终态、NPZ 字值比较和实际成本含义，没有重复那 9 项检查；核心 SHA 仍为 `75e8bf7a8b8d1a2b87d8aa223afcf8cd7fea82c00e969309056a87a43754495a`。

## 已修复并验收的具体绑定缺口

原比较器只强制要求 `freeze.files` 中存在 margin solver，未强制包含比较器本身、数值核心及协议；`freeze.model` 也可能漏掉实际数值读取的 `model.safetensors`。新版本在读取头及候选矩阵前要求这些必需键，核对 solver 的路径/协议 SHA，并要求 checkpoint 文件 SHA 与协议完全一致。它继续逐一验证所有列入清单的源码、模型和输入字节。

`check_registration_independent.py` 用微型合成文件树及假的空头回调覆盖 **9 个情景**：完整绑定对照；漏比较器、核心、协议或 checkpoint；checkpoint 身份替换；solver 身份替换；checkpoint 字节变更；漏候选 NPZ。8 个错误情景全部在头和候选的数值加载前被拒绝，失败报告保留，`complete=false`。结果见 `INDEPENDENT_REGISTRATION_CHECKS.json`。

作者新增的终态检查在修正 fixture 后重跑 **1/1 通过，0.027 秒**，见 `FINALIZATION_TEST_OUTPUT.txt`。它覆盖源/输入/模型变更与读取错误、freeze 本身改变、启动失败保留、最终哈希异常仍尽力写 RESULTS，以及终态完整性失败产生非零退出。没有重跑核心广泛测试。更新后的 `SYNTHETIC_CHECKS.json` 明确区分原 9 项核心检查与这次终态/绑定检查。

## NPZ、比较语义与成本

每个固定候选及原终态/执行 receipt 都必须出现在输入冻结清单。NPZ 以 `allow_pickle=False` 读取；父可写行先与固定 checkpoint 的 F32 行按 uint32 字值比对。新候选使用与原实验一致的 F64 加法后 F32 安装规则，再逐字比较所有可写行。不可写行仍继承同一父头。这个离线字值比较没有执行新候选的 greedy；任何字值差异都不能自动继承旧候选的实际模型成功。

比较器新增 checkpoint 头读取与候选 NPZ 读取的尝试/完成计数，并记录头读取耗时和 F32 元素数；每个案例的完整词表父 F64 头乘法原已单独计数/计时。`new_model_loads=0` 指未构造模型对象，不代表没有读取 checkpoint。整体 wall time 包含文件哈希和输入准备，不能与别的环境的旧时间直接组成速度比。

理论的精确算术范围/能量等价需要所有非零模式。实现的 Gram 秩、丢弃模式原特征 witness 和原坐标验收均为普通浮点诊断；拒绝不等于原问题精确不可行，接受也不是严格区间误差保证。两份参数列在一个进程顺序计算，载荷表是逻辑 F64 数字条目，未形成物理去中心化或真实网络流量证据。

## 最终身份

- `compare_actual_matrices.py`：`1229f2fa9a20b8d2d948acffbceaa8c1766b5cc0b6e485a0e98cd9e3080f9e9f`
- `target_gram_margin.py`：`75e8bf7a8b8d1a2b87d8aa223afcf8cd7fea82c00e969309056a87a43754495a`
- `PROTOCOL.json`：`de8d43f26264e9890588e964b3151314093a057d83a98882ac76f50c482bc58d`

结构化结论与完整检查身份保存在 `TARGET_GRAM_INDEPENDENT_REVIEW.json`。本次到此停止修改，后续仅由 root 发布冻结与执行十个已固定案例。
