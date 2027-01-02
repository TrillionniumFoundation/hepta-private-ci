# 原训练保存输出的真实提取与一维组合：V3 实际闭合

## 结论

原训练 job `rog:1a2d36f4e93-5600-28fb` 的 12 件保存 Tensor 已在固定 Torch 2.9.1+cpu 运行时完成一次提取。20 输入、10 源码、解释器与运行时身份前后接合；worker 只启动一次，1 次进入、1 次返回，H 与 child 均 exit 0，完整双流已经取回。

完整 worker RESULT 为 **1,773,050 B / 4cc9aaba4723a7437323309581db235b88f8d498c36a9ccc50b71d3db964675e**。28 个有固定 version 的原字页均验 chunk SHA、offset、EOF 和整件 SHA。此后仅用保存结果作独立字节与有理算术核验，**4,150 / 4,150** 通过；没有再次加载 Tensor、调用优化器、求新平方根、执行模型或访问 provider。

validation 选出的共同组合权重为
`4658105249 / 8589934592 = 0x115a50ba1 / 0x200000000`，
约 **0.5422748216660693**。权重及其来源先保存并完成 file/parent fsync，然后才解码 test 的保存 Tensor。test 只评价 old、new 和此固定权重。

## 实际结果与单位

以下十进制是保存精确有理区间的展示近似；完整分数保存在 RESULT 与独立接合报告。

| split | old 的 F | new 的 F | 固定组合的 F | 相对最佳实数端点的增益下界 |
|---|---:|---:|---:|---:|
| validation | -0.30454427977655724 | -0.30230270596174086 | -0.2967619040776639 | 0.005540801884076968 |
| test | -0.30276978189209475 | -0.30055808786031246 | -0.29469273249789135 | 0.0058653553624210845 |

对原保存机器端点再加逐行残差的严格外扩，增益下界仍分别约为 **0.0055408018840769286** 和 **0.005865355362421037**。

本结果的 F 是固定均匀 128 原子、delta=1、beta 的原 binary64 精确提升 `3602879701896397/2^55` 下的 variance-F。原子顺序为 64 image 后接 64 speech，两个任务各有自己的输入集合，不能改称同一 context 的图像/语音配对样本。质量由同一行的初末重建与共同 target 定义；组合是这两份真实保存输出的实数凸组合。

原训练终点的负结果完整保留：

| split / modality | old 实数 MSE | new 实数 MSE |
|---|---:|---:|
| validation / image | 0.10046407186341229 | 0.09454678929579315 |
| validation / speech | 0.01660437835565523 | 0.01963242278289252 |
| test / image | 0.09675998665131462 | 0.09122901840879998 |
| test / speech | 0.01693989678686244 | 0.019320558889342383 |

这没有宣称原训练使每个模态都改善。新的实数混合结果也没有宣称已执行混合 Tensor 的机器舍入、已支付双 decoder/储存/选择费用、已证明总体分布上的改进或已解决受限共享参数策略的全局训练。原字段 `physical_costs_admitted`、`actual_mixed_machine_output_admitted`、`population_improvement_claimed` 继续为 false。F 与原浮点 H 评分的值单位仍分开，未将它们数值等同。

## 来源与调用链

唯一 V3 H job：`1a2d3aa4589-5600-2d47`。
request digest：`0d18febf644fdee759d76281f14efc33458855c8a4cd02d89d57e76097c8ee21`。
run identity：`ndu-saved-output-extract-282018-r399-rog-v3`。

- 原 H stdout 238 B、stderr 0 B；两者 EOF、完整、durable。
- OWNER_RESULT 5,018 B / `0e581cd249372085c3b0b0b4ef6bc63a85892d5454064684afbcc20352304e91`。
- worker stdout 268 B / `d70c1d0776ce2070a13fdd25baa35a3fdd4197faa18c7bacc71062d54a0957fe`；stderr 0 B。
- 原父子均无 first_error、secondary_errors 或 pending signal。
- owner elapsed 5,692,979,872 ns；worker elapsed 5,112,975,053 ns。两者是不同嵌套时钟，不能相加当成本。
- worker 实际 CPU rlimit 900/960 s、AS 4 GiB、FSIZE 64 MiB、单 CPU、nice 15；墙钟及外层覆盖限额沿冻结合同。
- 第一 `torch_runtime` 调用前记录 torch/numpy 均未导入；pipeline 第二次记录两者已存在。两次均完整检查固定五源码及精确默认全局对象身份集合，没有清理 sys.modules 或增删注册表。

本次使用 weights_only CPU 加载这 12 件本次生产保存容器。原 pickle GLOBAL/OPS 白名单不变；额外默认 NestedTensor/_rebuild_njt 注册对象不因此成为本次文件可引用的新 GLOBAL。源身份检查限于已声明的模块，不声称完整第三方包或任意反射代码的形式化沙箱保证。

## 独立保存数据接合范围

`verify_saved_result.py` 不导入候选或 Torch，不调 isqrt/H/优化器。它核验：

1. 原 H/owner/worker 退出与双流、全部整件 pin、十个源码及解释器 before/after。
2. 20 输入及两次运行时检查中的完整 metadata 整数，使用 Python int 保留纳秒精度；不使用 JS 数字比较大整数。
3. 12 完整容器读取、四个模态/split 的 256 行、每行已保留整数平方和与精确 MSE/终值/diversity/残差、拼接顺序。
4. 直接按 128 个原子重算六个已保存点评价的均值与中央方差；只核原整数根的不等式，不生成新根。
5. 34 个已保存导数点的逐原子矩、原符号、32 步搜索与所选中点、Lipschitz 离散误差上界。
6. selection 文件原字与持久化记录、test 只用固定三点、两 split 的端点残差外扩和增益下界。

这份复核没有重新从 12 个原 PT 解码 Tensor；词级提取事实来自本次真实 worker 的严格读取与原保存 journal。独立检查明确以保留的整数平方和及来源回执为输入，不把原摘要 PASS 直接当作算术证明。

独立接合报告：269,391 B / `6c0496a5a0d87f96e944c397fd791593df088407e42d4aa92bf1fa70320be334`。

## 两个可消费的精确曲线文件

每个文件只投影 `work.splits[split].result` 中的 old_real、new_real、diversity 与两个残差界，并绑定完整 RESULT。没有重算曲线或运行二维优化。

- validation.exact.json：44,607 B / `fe330bcbdf48a9e6542d009035a3d204a3b6d7e61af50b293f7b67fde552646f`。
- test.exact.json：44,686 B / `0edeb32bc38bb8873d4a0f10d69ccdb4a4699064504613dbd518e2b39fb4b6fb`。

schema 为 `hepta.saved-output.curves.v1`；Fraction 保持 numerator_hex/denominator_hex。EXPORT_RECEIPT 同时说明 delta 与原子排列。后继消费者应自行冻结自己的来源、费用、评价和执行合同。

## 保留的失败与修订历史

- V1 唯一 extraction 在空默认反序列化 registry 假设处失败，work 进入 0；完整原失败仍保留。
- 固定只读诊断观察到 Torch 自注册的两个 canonical 对象，保存五份完整安装源；它没有 torch.load 或模型调用。
- V2 引入精确对象集合验证。V2 prepare 成功，但 worker 与 pipeline 的两次调用同受 fresh-only 限制，根审在 extraction 前发现阻断；V2 extraction 从未派发。
- V3 只将 codec 的 fresh-only 拒绝改为记录既有状态，并给 pipeline 再验 caller-owned journal。worker 原首调 fresh 门保持。V1/V2 源和回执不覆盖、不重放。
- 本地重新物化 RESULT 时一项“应有末 LF”的前置假设在任何写入前拒绝；原 RESULT 本来没有末 LF。随后从 28 个原字页按字节还原，没有追加或删除原件字节；MATERIALIZATION_RESULT 保留该事实。


