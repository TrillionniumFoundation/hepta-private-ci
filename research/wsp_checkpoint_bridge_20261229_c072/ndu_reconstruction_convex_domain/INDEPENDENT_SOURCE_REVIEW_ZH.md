# 已保存重建凸域诊断：独立执行前审查

## 结论

在固定输入和所声明解释范围内，未发现数学或接线阻断。本审查只读取三份新源码、协议、输入声明、数学说明及五份固定上游源码；核对声明与本地来源摘要，未导入 Torch 或被审 helper，未反序列化缓存，未运行阈值控制、坐标统计或模型。实际 16 件加载、68 件远端身份前后比较、版本和资源门仍须由唯一获准运行的原回执证明。

| 来源 | SHA-256 |
| --- | --- |
| PROTOCOL.declared.public.json | `3e2710bdc9f770ece6dde4bd0a29b1ec51bd4290bfe8e158f957a82903fe2615` |
| diagnose_cached_domain.py | `77eaf8f1c35de08d0ec0932963e337c28b244db3314a6c709899a55d4fb651fe` |
| cache_io.py | `7f1d679ab18f382f48f4c1386f29df21134de1235243f029eb73ec60e1ec7939` |
| cache_math.py | `5f3725e01b6ec0e0480fdca7a18eab598fdeaa736d2128528cfe07ae8a822894` |
| INPUTS.declared.json | `ce35374b21b23ba918c8c1c5fcee464c87ef7b6ca6c1c23342f4c8141b02ac22` |

## 精确数学

对 binary64 代表的精确有理数 (s=n/d,t=n_t/d_t)，两分子分别为

\[
N_I=-3n^2d_t+2(d_t+n_t)nd-n_t d^2,
\qquad N_S=d^2d_t-3n^2d_t+2n_tnd.
\]

共同分母 (d^2d_t>0)。源码用整数分子严格区分正、零、负，极值用正分母交叉相乘，输出约分整数的字符串；没有借浮点近零容差判号。最小/最大重建值同时保留 float.hex，可还原其原 binary64 数值。

图像下界使用 ceil64(1/3)、上界 floor64(2/3)，语音绝对值上界使用 floor64(1/3)。三个字面量及前驱/后继方向正确；运行时的六项 Fraction/nextafter 控制是声明的待执行检查，不在本次源审中冒称已过。对有限 binary64 取值，这些有向比较等价于所声明的闭合实数盒成员判断。

图像理想 sigmoid 平方误差曲率为 (2s(1-s)B_I)，语音理想 tanh 曲率为 (2(1-v^2)B_S)。缓存已舍入到 s=0/1 或 v=±1 时，前因子为零；源码另计饱和边界，并将负 bracket 的非饱和坐标数量单列，符合范围声明。盒外本身不推出非凹；即使所有已保存点 bracket 非负，也不推出全参数 Hessian 或整个候选域凸性。

## 原输入与缓存接线

读回上游实际 `training_data.py` 确认图像目标为 uint8→F32 除 255→F64，语音为 int16→F32 除 32768→F64。新 `prepared_targets` 逐句保持此顺序，并必须重现原 normalized tensor 的 shape/dtype/device/SHA；没有用精确实数 u8/255 或直接 F64 除法替代。语音长度以原 little-endian u32 解码成 int64，按原 source row 与 valid_samples 绑定，padding 被排除。

原 `training_evaluate.py` 的 FINAL 缓存六键、generation、rows 和 per-modality 文件名与新读取门相符。声明枚举恰为四臂×两模态×两划分；每件 64 行，全部预期 rows 为 0..63。新代码固定 `torch.load(weights_only=True,map_location='cpu')`，不回退至不受限加载，并要求普通 CPU FP64 tensor、固定形状与有限值。

上游 `training_models.py` 的同名文件有两个来源。此次复制件确实匹配当前 round 根文件 SHA `815c5c6cbb34422069b2c81c035b26d57b80ba40ae96cebd6a987dac181b85a8`，不是 source_history 中的旧 SHA `497a844edc22298ad364ec92aca6e08fc4de99cc4ebb2c0577b9c198c67224d5`。其 terminal 为图像 (y=-.25-\mathrm{MSE})、语音 (y=-.25-.5\mathrm{MSE})，与文档“负比例反转曲率、正均值归一化不改号”相符。

generation 的相等仅核保存元数据与缓存身份，不重新证明当时参数内容；本任务不恢复 latent/logit、重算原模型或重新拟合。缓存的 per_example_mse/continuation 仅作固定结构读取，没有据此声称新前向数值复现。

## 计数、资源及报告解释

声明原 inventory 为 7 raw 文件＋8 evaluation＋16 cache＋3 元数据＋33 source＋1 interpreter＝68。缓存最大 2,101,661 字节，低于每件 4 MiB 读取门；解释器另有 16 MiB 门。固定最大有效坐标求值数为 (8\times50176+8\times64\times4096=2498560)。逐行和逐缓存统计覆盖全部图像像素与原语音有效长度，没有用 padding 增加样本。

主路径在处理前和完成前检查实际 self cgroup 成员、memory.max≤2 GiB、CPU quota≤1、单 CPU affinity 和 nice≥15；解释器/CPU Torch 版本、150 秒内部期限及外层 180 秒合同固定。失败保留已有进度，不允许换输入、配置或自动重试。运行后应按实际 cgroup/工具回执说明资源状态，不能从本源审推测 OOM 或执行成功。

四臂共享输入，1,024 条配置行记录不等于 1,024 个独立样本；独立的 modality/split/row 索引最多 256。VAL/TEST 已暴露，TRAIN 未保存且本任务不补造。这是原图像/语音研究的已保存点诊断，不等同 Laya PRICE/ACT，不产生市场收益、泛化、权重候选或生产晋级结论。`COMPLETED_CACHE_DIAGNOSTIC` 仅表示原固定矩阵完成统计与检查，不表示盒域或模型质量通过。
