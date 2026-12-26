# V82 执行前增量与审阅入口

## 继承部分没有改动

V81 的 `artifact_binding.py`、`exact_words.py`、`semantic_policy.py`、`semantic_taps.py` 和 `full_tap_binder.py` 五份源码逐字复用。仍为同一五特征、177 世界、10,740 个所需状态、6,455 个继承组、14,930 个组内等值比较。原四源 program SHA 和 32 项实际资格结果均由请求绑定；没有重复运行资格或修改原 V81 文件。

## 四个新增支持文件

| 文件 | 职责 | 不属于其职责 |
| --- | --- | --- |
| `full_tap_once.py` | 单次受限入口、预载闭合、原件检查、精确文件审计、调用原 binder、终态记录 | 选择系数、调用模型、证明全问题可行 |
| `runtime_inventory.py` | 实际解释器/标准库/缓存/映像原字，映射设备与 inode 核对 | native owner 或抗恶意解释器证明 |
| `output_sink.py` | 固定 178 份数据文件的有限 create-only 写入、fsync、完整读回、索引 | 修改原输入、重试失败输出 |
| `freeze_source.py` | 一次来源准备，导入定义、核原文件 SHA、冻结真实 runtime/profile/request | 完整 binder、world 解码、tap 或模型调用 |

全部源的完整 SHA 在 `SOURCE_FREEZE.json`，实际命令在 `EXECUTION_REQUEST_FROZEN.json`。准备器已完成一次，CPU 0.752194429 秒、wall 0.768002543 秒、max RSS 32,968 KiB。来源准备日志明确 `AST_only=false`，因为导入了已固定模块定义并执行四源 live code/import/literal 闭合检查；没有计算特征或解压原世界。

实际 Python 3.12 runtime 包含 130 个文件、29,859,358 B。正式执行必须使用同一隔离解释器和未创建的专属 pycache prefix；动态 import 在科学期禁止，ZIP `cp437` 模块及 codec lookup 已预载。读权限明确包含 178 数据文件与 6 个控制文件，故完整读回不是未声明的额外读取。

## 唯一待审请求

- `REQUEST_FROZEN.json`：3,922 B，SHA `8659fcbb1e6e3d8880f3e46b5258ddeac2aeea8e0a0700e1a200e8b181d2881f`。
- `full_tap_once.py`：12,406 B，SHA `088701f49a66ce419c9815e9828064c1200d27b820e8a413e2787dacd0282ea8`。
- `RUNTIME_PROFILE_FROZEN.private.json`：37,906 B，SHA `8757b5f667110548526415dbeab025d0f4310867fc5fa89267f39d19e3e09772`。
- `SOURCE_PREPARATION_RESULT.json`：1,563 B，SHA `654cc33284467964ab436908b21719ce3fadb7269ff8b243273077177f340392`。

限制为协作 CPU 20 秒、内核软/硬 22/23 秒、256 MiB、alarm 30 秒、outer 35 秒另加 2 秒强制终止宽限。此处没有以来源准备耗时预测完整科学耗时，超限保留真实失败前缀。不因混合常值计数、输入失败或资源不足重试。

五列各自等于 6,455 才能宣称这些 tap 在全部继承组内常值。每世界原始状态表保留全部精确值，即使混合结果也不丢弃。该判断不等价于全部 18,545 条约束可行，不是参数预算或 NDU 改善。当前 `actual/` 尚不存在，正式科学调用数为 0。
