# 远端更新后第二次全树复核

2026 年 12 月 13 日纽约时间约 04:02 固定[第二批分支头](current.tsv)，随后从全部可纳入的根重新展开并核验源码。第二次快照包含本研究在 [8d047e2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8d047e21509e2efb0cb9a6a45db892f846c5264a) 的中间版本。此后提交与未来远端变动不计入两批分母。

|指标|第一批|第二批|
|---|---:|---:|
|全部分支头|6,882|6,743|
|按原约定只计引用|302|302|
|展开分支头|6,580|6,441|
|不同提交 / 根树|6,405 / 6,368|6,268 / 6,231|
|目录树对象|78,617|77,977|
|文件出现位置|91,826,215|90,525,252|
|路径 / 文件对象|211,908 / 231,880|212,965 / 232,464|
|文件对象总字节|19,250,044,798|19,266,705,904|
|六类文本对象|91,772|91,892|
|读取字节 / 行|1,513,801,723 / 33,818,351|1,512,067,789 / 33,753,974|

[差异表](changed.csv)中 147 个旧头不再出现在第二份清单，新增 8 个头，另有 5 个同名头变化。主线和全部保留引用相同。研究任务只向本次的独立研究分支写入。这里不推断其他头消失的原因。两个集合按身份取并集，共 213,015 条路径、233,025 个文件对象、92,364 个六类源码及文本对象。第二批新出现 1,145 个文件对象，六类文本新出现 592 个。七类定义仍在 30 个头，与 Rust 路由同头仍为 2。路由路径由 166 增至 174，V4 显式宿主路径由 1 增至 2，其中之一是本研究分支。

## 需要吸收的新进展

- [R15 同时决定四路动作](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/395a48d61a5b73f1ddd605106767bf6aa6cf7f9f/qualification/decentralized-cell-learning-r15-20261213/joint/README.zh-CN.md)使用可用动作集合做匹配。模拟中的四路成绩从 107.25 到 121.95，单路 16 步仍可达 123。应保留通信内容、并行轮次和单源最强对照。[同分支结构组合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/395a48d61a5b73f1ddd605106767bf6aa6cf7f9f/qualification/decentralized-cell-learning-r15-20261213/adoption/README.zh-CN.md)在给定任务生成器中达到 256/256，对照 132/256。优势来自已知结构的组合能力。应追问学习细胞能否在一个独立的任务族上自己构造出同类组合器。
- [HCSN 同拍反馈](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f2c48412a838f52cd94fc7e75f71e21a6fa3715/experiments/hcsn_rollover_flow/events/FEEDBACK.md)展示双节点、同拍互读时的多解例子。回返需要明确时钟和可见状态。对此新建[精确排程和 HIA 时序校验](../../schedule/README.zh-CN.md)。
- [多模态输出 V10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6872309defd86dcbd6c62392ae39528261240bc/experiments/multimodal_output_portfolio/v10/human/README.md)的 412 条原片感知请求中，看到先导回应的损失 0.327667，隐藏时 0.334567，调温对照 0.327463。新增信息和风险偏好分别消融才可区分。外部历史感知评分的目标与直接评价当前生成器不同。
- [WSP R17 的终态复盘](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/179744d7162a99509504be3cf490b7bb064a10fb/qualification/wsp_conditional_20261213/e2e_extra/README.zh-CN.md)中，已计价的方向毛变化低于点差成本。学习细胞需根据真实成本后的终值验收，报告每条策略跳过的请求和缺价，不凭参数拟合误差放行。

上述四项数值来自各自分支的固定报告。它们不计入本次训练和资格测试次数。在本目录执行 `python3 -B compare.py` 检查快照、变化表、树清单和路径共同出现矩阵。复建时分两次按[上级说明](../README.zh-CN.md)操作，各自使用对应 current.tsv。用两份完整重建目录作为 compare.py 的第一个和第二个参数可另核对并集。全对象长度提取需要完整的对象表。原统计复用了上一批已验长度，仅从新增对象获取新增字节。
