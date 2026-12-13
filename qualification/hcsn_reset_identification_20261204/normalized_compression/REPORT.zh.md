# 正核压缩 v1：完整失败记录

本轮按已经封存的 9 个锚点、54 个正矩、HiGHS dual-simplex 协议执行一次。进程 exit 0，但科学构造失败：solver status=4，success=false，message=(HiGHS Status 0: Not Set)，iterations=0，objective=null。没有返回权重向量，没有 compressed table，也没有任何压缩加速测量。

随后按原计划，把同一原始 NPZ 的 SHA256 绑定给事先独立封存的 Decimal verifier。它以 exit 1 拒绝：缺少 compressed_log_weights。complete=false、certified=false、nodes_committed=0。这个拒绝验证了没有把失败产物当成候选；它不是误差证书通过。

| 项目 | 原始结果 |
|---|---|
| Producer job | 1a2449b50d6-e37d-da71 |
| Verifier job | 1a2449ddba6-e37d-daaa |
| 环境 | CPU；Python 3.14.4；NumPy 2.3.5；SciPy 1.16.3；单线程 |
| LP 调用计时 | 0.07011329801753163 秒 |
| Producer 主段计时 | 0.09672552900156006 秒，排除 imports、最终 JSON 和云生命周期 |
| 原 NPZ | 118654 bytes；SHA256 d3102527842d0e155a0c94082019e4a8821e02b65154e73d3b7178085b305cc3 |
| Producer results | SHA256 24d346c1e7dec09e7b76ee6bce1dff0b4f9579ac986d2fd3bb8aefa89ce9ebd8 |
| Independent interval nodes | 0 / 6701 |
| 新训练步数 | 0 |

全部 35 个原产物和执行控制记录列于 remote_execution/GIT_OBJECTS.json，逐原字节 Git SHA 核验；没有重编码 NPZ、重跑 LP、换锚点或修改门。没有进一步触碰 effect unknown 的 seed65029 请求。

status 4 未给出数学不可行证书，不能据此判断正权重压缩不存在。后续 normalized_compression_v2 使用另行声明的正 nullspace 消元构造，保留本次失败，重新绑定其独立执行与候选；全区间误差门不变。对于浮点存储矩阵，A*ones 和精确单位右端也须区分，不能仅凭近似归一化声称 v1 的严格线性系统必然可行。
