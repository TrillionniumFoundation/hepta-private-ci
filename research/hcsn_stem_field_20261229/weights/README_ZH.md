# 实际模型权重的集中读取

`model_snapshots.npz` 按原保存数组逐位复制了四份实际读出权重，没有重新求解或训练。
此文件便于检查权重；原始可加载模型目录、manifest、状态及源码另存于最终证据包。
它不是新定义的生产 checkpoint 或已经部署的 foundation model。

| NPZ 数组 | 形状 | 每模型存储系数 | 含义与资格范围 |
|---|---|---:|---|
| `before_26` | 11×4×26 | 1,144 | 冻结 v3 父模型；CPU、完整有限协议 HIA、GPU 推理对照 |
| `edited_26` | 11×4×26 | 1,144 | 两个角色的观察规则改写后；完整执行与集成证据见主报告 |
| `freshness_27` | 11×4×27 | 1,188 | 新增观测过期特征；CPU 和 HIA 读出资格 |
| `timing_28` | 11×4×28 | 1,232 | 再新增执行时间不足特征；CPU 和 HIA 读出资格 |
| `metadata_utf8` | uint8 字节向量 | — | JSON 编码的原 manifest、源 NPY 摘要、模型身份与资格范围 |

读取时使用 `allow_pickle=False`：

```python
import json
import numpy as np

with np.load("model_snapshots.npz", allow_pickle=False) as saved:
    metadata = json.loads(saved["metadata_utf8"].tobytes().decode("utf-8"))
    weights_28 = saved["timing_28"].copy()
```

行顺序、旧特征顺序与模型身份记录在 `metadata_utf8` 的原始 manifest 中。
28 维特征是旧 26 维后接 `stale_observation` 和 `insufficient_execution_time`；
元数据 profile、缺失行为、时间单位及阈值必须按
[特征增长报告](../feature_growth/REPORT_ZH.md) 实现，不能仅改变张量宽度。
四份权重来自 CPU 明确赋权或等式约束求解，optimizer 和 backward 调用均为零。
27/28 维模型不继承 26 维模型的完整 GPU、stateful owner 或桌面任务资格。
