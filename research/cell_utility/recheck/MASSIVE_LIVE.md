# 三位教师完整跑完一次现场更新和三次撤回

[预案](MASSIVE_LIVE_PLAN.md) · [现场收据](mass_live.json) · [另一台机器逐轮复核](mass_live_check.json) · [算法和缓存对照](MASSIVE_LIVE_CONTROL.md) · [现场收据测试](test_mass_live_run.py)

**已补齐[此前中断的三教师路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24425038a3e0ca91a102786860d12a482c99f80a/research/cell_routing_20261226/MASSIVE_ONLINE.md)。** 2026-12-27 08:37:45 至 08:41:20 UTC，在同一台 RTX 4060 上重新从第一位开始。按预案保留同一版 SDK、固定表示和归档训练校准。三个教师均完成本地模型前向、只读 SDK 会话、验收、即时编辑。每轮有四个待定会话，GPU 前向依次执行。没有接触真实用户、联网模型、隐藏推理或交易。

|模型|首步前向|次步前向|唯一选项免前向|完整通过|仅首步|拒绝|新增领域 / 意图|会话段秒|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|SmolLM2 360M Instruct|712|580|132|20|25|667|45 / 20|45.644|
|Qwen3 0.6B|712|674|38|71|79|562|135 / 68|40.433|
|Qwen2.5 0.5B Instruct|712|648|64|39|33|640|46 / 26|38.648|
|合计|2136|1902|234|130|137|1869|226 / 114|124.725|

每位面对同一批 712 个公开任务。先验和 712 行训练分差均已存在。现场 4038 次前向，收到工具返回后若只剩一个动作就直接选择，否则再调用模型。校准以全训练档定中心，并检查每个本次动作与归档相同。SDK 本身没有提供行为好坏，宿主拿公开参考答案算终局及首步对错。学生不向教师暴露选择。同一示范被多位教师支持时只计一次。会话段含本轮更新与复算，未计载入、准备和销毁。顺序固定，不能凭这些耗时给模型或更新方法排名。

## 独立复算的范围

从公开任务表示和有序动作重新拟合两个正则线性读出。534 轮均在本轮四条观察之前计算预测。三段共享 / 分层读出分别命中 364 / 145、371 / 290、380 / 333。三份事件摘要、编辑数、支持状态、下一批 2200 条决定的摘要及三次撤回全部匹配。与缓存对照去掉模式和调用计数的差异后，复核结果逐项相同。不能把重复题上的预判上升当成对新任务的提升。

|撤回来源|直接支持的领域 / 意图|失去全部支持的领域 / 意图|剩余领域 / 意图|撤回毫秒|
|---|---:|---:|---:|---:|
|Q|150 / 71|118 / 59|108 / 55|18.36|
|S|45 / 20|36 / 16|72 / 39|5.91|
|M|72 / 39|72 / 39|0 / 0|11.45|

过程内部报告的四类绝对偏差最高约 6.91×10⁻¹⁴。独立求解无支持时直接恢复先验，再验动作摘要。此处核对数值行为和本次进程的撤销。观察器不保证他处副本同步删除，收据本身也不能证明谁消耗了多少算力。

## 复跑和故障记录

使用[原始入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24425038a3e0ca91a102786860d12a482c99f80a/research/cell_routing_20261226/massive_online.py)及其同提交依赖。Python 3.12.3、openai-agents 0.30.0、openai 3.76.1、NumPy 2.3.5、tokenizers 0.22.2、Jinja2 3.1.6、本机 CUDA 引擎。禁用跟踪，模型目录按原实现放置。固定 Hugging Face 仓库提交如下。

- Qwen/Qwen3-0.6B `c1899de289a04d12100db370d81485cdf75e47ca`
- HuggingFaceTB/SmolLM2-360M-Instruct `a10cc1512eabd3dde888204e902eca88bddb4951`
- Qwen/Qwen2.5-0.5B-Instruct `7ae557604adf67be50417f59c2c2f167def9a775`

重建中 Qwen3 首次传输未完成，保留已取部分，分段合并后两次核对完整权重。缺少权重期间启动尝试未产出任何收据。第一次齐备后启动在导入 route_panel 处失败，补上同版本的 route_panel、circuit_panel、mix_panel、transfer_inputs、route_policy、four_input、four_build 后，入口原样运行。保留本次 10239 字节结果，SHA-256 为 `308db300b9d480d1ea9c0d866c477f69e254e2384a31621e09355daaf00f1c31`。本目录不分发模型和请求原文。

从 research/cell_utility 运行。第一行复算不导入 SDK，第二行另验缓存一致与八种拒绝输入。第二行是带参数的模块，直接用 unittest 发现不会运行这些检查。

```sh
python -B -m recheck.mass_live_check "$MASS" recheck/mass_live.json | cmp - recheck/mass_live_check.json
python -B -m recheck.test_mass_live_run "$MASS"
```
