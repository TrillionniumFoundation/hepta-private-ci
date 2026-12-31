# 在线校正的物理写入和逐次读取

用 [ReDial 预注册规则](redial_stream_zh.md)在另一台主机复算。源归档和训练表不变，新版 Python 枚举同一对话还有 0、1、2、至少 3 段用户发言的四种延续，并从本次全部待定项重新计算余额。只在会话结束后更新按地址累计的证据。每个前缀都不读取未来标签。决策过程不读历史实验报告，对完整结果的比较在本次推理结束后做。

[初版](redial_recompute_initial.py)在末端校准复核时中止。错误是把箱残差增量的范数当作要扣除的基线。它得到的近、远两项分别为 310521305277、2502798193604 个 Q32 刻度。正确的差应为更新后残差范数减原残差范数。修复只改变核对项，完整预测流摘要一直是 feaae89e 开头。[更正后的独立复算](redial_link.json)在两个视距的精确计数、峰值、改动次数、步长直方图和 11,551 个位置的预测摘要上与 Node 一致。

## 实体运行

ai395 的原始 520ed306 父件先分裂出 3d27fff5 计时子代。通过九窗训练计数一次写入 437 个位置，所得整体权重摘要与 [17 步历史](redial_physical.json)的最终摘要相同。随后执行真实物理读出和 64 次 HIA 计算获得 fixed8，作为推理基准。每次获准改变概率时，调用[物理端口](redial_port_zh.md)写 16 个浮点权重，完整 24 层读取，HIA 独立解码核值，撤销后才交付。未改变的 10,111 次直接使用基准表，不为其计入物理改写次数。

|检查|结果|
|---|---:|
|会话 / 位置|1,342 / 11,551|
|有不同候选 / 实际改写|11,495 / 1,440|
|交付 / 拒绝 / 撤销|1,440 / 0 / 1,440|
|改变 F32 项次 / 复原项次|21,389 / 21,389|
|最大数位误差 / 允许上限|0.000048863 / 0.25|
|保护输入 / 每个末态维度|2,318 / 1,024|

[实跑记录](redial_link_live.json)中全部变动的近、远 Q32 顺序摘要与纯整数独立复算相同。保护域按初始化、满载对照和结束分别核验，不逐步对整个模型求哈希。[端口自检](redial_link_smoke.json)另有七项不合法业务输入被拒。最终恢复到相同计时子代。该实验中，对话证据、风险和批准逻辑仍在宿主整数程序中，物理列是短时输出通道。它验证写入、前向和撤回，不能证明模型从这些改动中保留了可迁移能力。[原始统计拒绝结论](redial_result_zh.md)仍成立。

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum -c redial_link.sha256
python3 -IB redial_port.py --graph
python3 -IB redial_port.py --smoke "$PARENT" | cmp - redial_link_smoke.json
python3 -IB redial_link.py "$ZIP" | cmp - redial_link.json
python3 -IB redial_link_live.py "$PARENT" "$ZIP" | cmp - redial_link_live.json
```
