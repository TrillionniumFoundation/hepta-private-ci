# 固定 J、实际 F32 安装的有界纠正实验

## 本摘要的身份

这是依据固定实际记录**新编写的发布摘要**。此前未发布的 ACTUAL_RESULT.md 在临时工作区丢失；本文件不是旧文件的逐字恢复，不沿用旧摘要的哈希。原科学结果、冻结执行源码和早期独立审阅均不改动。

## 结果

三个预注册 epsilon 各观察固定预算的 12 点。全部 **36 点均未达到绝对输出残差 L2 ≤ 1e−6**，三个终态均为 `point_limit`。协议执行完成、原父状态恢复通过，不等于逆问题求解成功。

每步复用最初 J 和固定 Gram，根据实际安装后的两标签输出纠正 section 坐标：\(z_{k+1}=z_k+t-F_{\mathrm{F32}}(\theta_k)\)。方向从同一父模型生成，全部参数做 F64 加法后存入 F32，候选观察后恢复父模型。该有限精度轨迹不构成连续映射的收缩证明。

| epsilon | 第一点残差 L2 | 固定最终点 index 11 残差 L2 | 最终残差 / 1e−6 | 终态 |
|---:|---:|---:|---:|---|
| 0.001 | 8.751724872521876e−5 | 7.791583737241861e−5 | 77.91583737241862 | point_limit |
| 0.01 | 4.180806267226930e−4 | 2.324193857719147e−4 | 232.41938577191472 | point_limit |
| 0.05 | 5.965828688480414e−4 | 9.616672309203367e−5 | 96.16672309203367 | point_limit |

没有选取轨迹内最小值代替终点。首点与原 inverse 单步的系数、安装状态及输出一致。相邻残差并非持续下降；这些观测不提供连续 Hessian 界，也不证明参数场目标不可达。

![三组全部十二点残差](figures/FROZEN_J_RESIDUAL_TRAJECTORIES.png)

三面板使用相同对数纵轴并保留 1e−6 门限；数据、SVG、图注和绘图源见 [figures](figures/)。绘图没有新增模型执行。

## 工作量、成本与恢复

普通前向 **38 次**，其中候选 36 次、父控制 2 次；**76 prompt visits、9,728 token visits**。loader 另列 2 次 backbone probe、32 token visits。section 求解与候选安装各 36 次，新 reverse AD/JVP 为 0。

科学主体 wall/CPU 为 **106.55567902000621 / 155.50268795600002 秒**；launcher wall 为 107.708450444974 秒，外层 wall 为 **108.1577317789197 秒**，wait4 子进程 CPU 为 156.709326 秒。子进程峰值 RSS 为 942,759,936 字节，采样进程组峰值为 965,816,320 字节。这些时间范围相互包含，不能相加；采样组 RSS 可能重复计入共享页。

固定 launcher 的 `child_returncode=2`，外层的 `execution.returncode=2`，owned process group 已停止。2 对应已知的科学门未达标终态，没有自动重试。原归档清单另有 `scientific_process_returncode=1`，与两份执行回执不同；清单保留原字节，本摘要以固定 launcher/outer 为实验退出码依据，不静默改写清单。

原运行覆盖 76 个参数张量、14,067,712 个参数元素、1 个注册 buffer。36 份安装明细合计 2,736 条参数记录；37 次恢复均通过，父状态 SHA 为 `05e0a519073cb098d09d86a130d6aa6f58d6fe1aef3551265a479c9af13017a2`。36 个候选与父状态合计 37 个不同身份，前后父控制一致。

## 固定材料与解释范围

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| [主结果](FROZEN_J_CORRECTION_RESULT.json) | 74,340 | fcb775933a6baaa2a8aa6201c189c5a874f2d4828b541b0d448ccc8169984eb5 |
| [外层回执](FROZEN_J_CORRECTION_OUTER_RESULT.json) | 12,315 | a29b8fad67a2689aa69709d043d562b6aa16ee21598d9b1f374a06e7df7774d7 |
| [完整 core](CORRECTION_CORE_RESULT.json) | 145,040 | 84a092c6a7609193b70073b963fed49dedddeacee5a6c98c74b74504948d922e |
| [完整 JSON ZIP](evidence/Hepta_PFT_Frozen_J_Complete_JSON_Evidence_20261219.zip) | 818,709 | 33db063f491f84b7566a1c0c24daae3c3b37ad05029edabe273a73ed33354872 |

归档 95 个成员共 3,576,917 原始字节，**排除仍留原主机的 38 份观察 NPZ**。独立补充核验读取 JSON 并检查身份、覆盖、计数与汇总算术，没有重读原参数、J 数组、buffer 或 NPZ，没有重新安装模型。

[早期紧凑审阅](analysis/INDEPENDENT_FROZEN_J_ACTUAL_REVIEW.md)保留当时的范围；[完整 JSON 补充审阅](analysis/FROZEN_J_FULL_JSON_AUDIT_ADDENDUM.md)单列后续证据。[核验脚本](analysis/verify_frozen_j_json_addendum.py)保留实际执行版本；工作区布局见[分析说明](analysis/REPRODUCTION_LAYOUT.md)。不从这些结果推导泛化、全局权重恢复、连续可达性或训练加速结论。
