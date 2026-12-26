# 三次增量审计与训练结果复算

2026 年 12 月 25 日美东时间 21:35 左右再次核对两仓主线。[上一批](REFRESH.md)的 Hepta 签出为 5bb826a4，Chain 仍为 [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e)。每次按相同的 15 种后缀重读主线常规文件，并另验所有增量内容对象，包括范围外二进制文件。路径遍历、文件身份、声明检索和端到端执行是不同层次的证据。全路径计数不能推导每行语义都审过。

| Hepta 版本 | 路径 | 范围内文件 | 范围内字节 | 相对前一行新增和修改 |
|---|---:|---:|---:|---|
| [5bb826a4](fresh.json) | 18,918 | 11,518 | 129,226,030 | 见前轮 |
| [11384a64](latest.json) | 19,017 | 11,571 | 129,652,506 | 99 新增、2 修改，1,478,476 字节 |
| [a7c1c3e0](v2_snapshot.json) | 19,055 | 11,592 | 129,775,369 | 38 新增、2 修改，498,184 字节 |
| [6d5a8bf8](v3_snapshot.json) | 19,164 | 11,660 | 130,200,352 | 109 新增、3 修改，993,197 字节 |

四次签出间的 Hepta 更新都在研究目录，codex-rs 根树仍为 0cf15ef38da5904b6c2c99cb7488fc75324a4201。[实际宿主检查](../host/import_owner/README.md)的适用版本因此可以精确定位。不能据此认定主线已默认获得观察授权。Chain 此时仍有 41,872 条路径，按相同扫描规则复核 5,123 个文件共 75,525,027 字节。[311 个可见头](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/98848e7ee978975a19d89abf49b29cb04f538065/qualification/trajectory-useful-learning/public_fit_heads.md)中，按旧基准去重最多 31 条异路径异内容，按 293 个头全量排除则真正新增至多 2 条。两种口径都凑不出新三组各 20 条合格样本。

本轮核对 3 次一阶父提交和全部 112 份增量文件。新主线包括 147 参数版本的研究结果与三偏置版本的实现，后者在此签出中没有新一批测试结果。Chain 的[331 分支复查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/81e71b4ab99606a5aff45c1aeb971f53c381f94d/qualification/trajectory-useful-learning/public_fit_next.md)覆盖 329 棵根树。新增 20 个头、更改 3 个头，按全部旧路径及内容排重后无新增候选。

## 主线算法复算

[首版](../budget159/README.md)匹配 96 项测试指标，两个选型都退回旧 E6。[主线 v2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a7c1c3e01c1ed54afd3af60600190e291b610d8c/research/wsp_continuation_20261225_e044/ls159_v2)更换训练、选型、测试世界并在教师目标里给每次调用加价。本机从同一 E6 原归档重建，核对 17 份 Python 源码、训练和选型输入、二次型、10 份候选参数、选择与环境。拟合结束后才交付独立律文件。原始模型归档含两条律，进程内拆分不能证明组织上的独立保管。

[复算器](../budget159/replay_v2.py)只在本机拟合完成且非计时字段通过后注入公开的原测试抽样。新回执按实际用时重新生成，校验原抽样对原锁的绑定与新评测对新锁的绑定。[结果](../budget159/reproduced_v2.json)匹配 168 个测试指标及 4,000 次配对重采样非计时字段。两种选中方案在 64 个世界都只调用一次并立即提交，每世界两个方案的收益分布完全一致，但完整状态图上的动作串仅 48 组相同。独立律的 J 从 −.26213 降到 −.29269。不能按调用减少直接记功。

[本分支价格与访问加权](../budget159/pricing/README.md)使用首版 32 和 16 个世界，另抽 64 例。与主线 v2 的探索菜单、加权、世界和约束对照不同，不能合并分母。建议在汇报中分别保留两个失败结论和[结构压缩的正结果](../budget159/README.md)。

## 宿主与算力

[主线 Pocket4 汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a7c1c3e01c1ed54afd3af60600190e291b610d8c/research/wsp_continuation_20261225_e044/pocket4/pocket4_current_summary.json)记录美东 20:11 的状态，已完成 114 项，失败 2 项，在跑 0 项，暂停新训练。记录提到宿主内存压力和前向与训练所需窗口不匹配。当前段 43 次采集失败、报价为零，未刷新训练数据。该快照只反映记录时的特定适配器。本文实验来自当前独立 CPU 工作区，没有把历史设备或云任务认证为本轮运行。

在研究根目录以包含指定提交的独立工作树核验。运行与原协议一致的 Python 3.12.16、NumPy 2.3.5、OpenBLAS 0.3.30，第二组输入是 v2 根目录和原 E6 归档，输出为新文件。

```sh
python -B -m recheck.latest "$MAIN_TREE" | cmp - recheck/latest.json
python -B -m recheck.v2_snapshot "$MAIN_TREE" | cmp - recheck/v2_snapshot.json
python -B -m recheck.v3_snapshot "$MAIN_TREE" | cmp - recheck/v3_snapshot.json
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python -B -m budget159.replay_v2 "$V2_PATH" "$E6_CHECKPOINT" "$NEW_RECEIPT"
cmp budget159/reproduced_v2.json "$NEW_RECEIPT"
```

## 147 个原参数的复算

[复算器](../budget159/replay_v3.py)在空目录还原上游 19 份协议源码，排除后加的审阅脚本，剥离独立评价律再拟合并选择。比对候选和完整保存字，重用原先公开的 64 个世界。两轮完整重放的公共字段一致。第一次尝试缺少线程环境设置，另一次到达回滚时重放器只代理了抽样接口，缺少文件同步方法。补全真实文件操作后重新开始，保留上游断言。[回执](../budget159/reproduced_v3.json)核对了全部 168 个测试数值和 4,000 次配对抽样结果。原始与零修改的 64 份动作和 128 份分布逐项相同。试验覆盖真实模型上的修改、原 Actor 的行为和暂存恢复，未新增世界。

| 独立评价 | 平均收益 | 尾部损失 | 调用 | J |
|---|---:|---:|---:|---:|
| E6 | .087624 | 1.172934 | 3.057973 | −.236189 |
| 直接解 | .088422 | 1.214577 | 3.859198 | −.253815 |
| Adam | .087495 | 1.220279 | 3.868088 | −.256255 |

两种律都只有直接解的均值一项达标。直接解没有反向梯度，Adam 四个价位共 16,384 次，二者都确实回滚到原始归档。单独的梯度计数不能度量端到端速度。新[按路径生成权重的设计](../budget159/writeback/PLAN.md)改用可达动作约束。

沿用上节环境，V147 指向版本 6d5a8bf8 的 head147_v3 目录。运行
`python -B -m budget159.replay_v3 "$V147" "$E6_CHECKPOINT" "$NEW_RECEIPT"`，完成后与 reproduced_v3.json 逐字比对。
