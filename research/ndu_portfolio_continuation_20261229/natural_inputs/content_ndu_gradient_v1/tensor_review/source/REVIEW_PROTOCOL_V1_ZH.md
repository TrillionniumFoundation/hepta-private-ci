# Content NDU 实际证据独审协议 V1

这是对唯一原执行的只读审计，不是新科学实验，不导入任何模型或 NDU 源。原根固定为 continuation-20261229/execution/content_ndu_gradient_actual_rog_v1/content_gradient_work。QUALIFICATION 的 SHA=f353c465399270c6466348a18eb3d23d6b2f5fd6516d7ffd5155e5ffc49c5dc9；RUN=a7d8f4e98ad393cfa5c55276eb7eadaf9c7ab4aa9aeb46080a294bd6121e9d13；科学 freeze=c1f49eea407b7da4b44d3ce1bf57f8ca247a9c938f3b00a1762178b73ae86761。

## 范围与资源

四个 Python 文件分别负责通用只读身份/记录、JSON/实际 hooks 重计、已有 Tensor 数值关系、单次入口。唯一执行者 runtime 在 root 审源后运行；1 CPU affinity、继承 AS16GiB、1 Torch/BLAS 线程、60s 独立审计截止；请求 H 2GiB，真实 aggregate 硬门以外层回执为准，不从 AS 或请求推断。输出必须在原件根之外新建，无覆盖。audit 源/全部读取原件前后身份记录；错误保存原检查进度/trace，不改变科学原失败/成功。

Torch 仅用 weights_only+CPU 读取38个已保存Tensor文件及2个原checkpoint；不构建模型、不调用forward/backward、不重新抽取方向、无新求根/更新。NumPy和stdlib只算已有数据的损失、矩、H(U)残差、显式alpha、梯度范数/差异和方向内积。私有Tensor/原输入均原地只读，不复制到公开报告。

## 逐项检查

- 原source14件/运输来源、8输入、6先决原件和所有before/after关联；单次attempt、环境/资源、exit、全树静止、原错误列表。
- 逐行重计全部模型/stem/decoder/Linear/block hooks及28个真实stage；不把dense MAC当全部CPU。
- 28 forward、2 backward、80×28根迭代的原trace和诊断门；12双步长方向用保存的两侧U逐项重算原FD/误差/容差/weak标志。
- 38 Tensor逐字hash，22原FP32参数到FP64逐值对应与restore，18 active组数、6固定方向形状/单位范数、全部实际输出及latent=四state拼接。
- 从保存reconstruction/target/mask独立算per-example loss和continuation；用保存U直接代入方程，不解新根。
- 从保存Y/U算alpha，与保存continuation adjoint比较；解析reconstruction梯度亦与实际保存adjoint比。AD/显式chain逐Tensor及逐组误差/范数、实际非零组/路径、speech padding精确零、方向内积与报告绑定。
- 保存的完整神经Jacobians没有被独立重算；实际RNG/active flags/执行来源依赖原report与已审源码，不能称第二次神经回放。

## 容差与结论层次

原科学allclose门2e-12+2e-10×|reference|、FD门2e-8+2e-4×max幅值及2e-12根诊断全部保留。只对跨Torch/NumPy求和产生的已保存摘要重算使用1e-18+5e-12×|reference|一致性容差；保存方向单位范数用5e-13绝对误差。这些是审计算术一致性门，不放宽原科学门、不构成完整舍入误差定理。所有weak、零梯度、失败都保留。即使审计通过，也仅确认两套独立四训练样本内容图的一阶局部资格；不宣称质量改进、共同语义联合分布、学得初态或长期记忆。

入口：python -B audit_actual.py --root <原根> --output <新审计目录> --source-freeze-sha256 <本目录冻结SHA>。源就绪不表示已经执行；不自动重试模型或审计。
