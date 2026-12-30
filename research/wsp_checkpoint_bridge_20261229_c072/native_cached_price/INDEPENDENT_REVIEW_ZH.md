# 原生 Torch CPU 缓存 PRICE：独立窄审查

日期：2026-12-29，America/New_York。只读冻结源码、协议、实际 RESULT 和执行回执；未重复运行、拟合或修改候选，未改旧试验与已发布review。

**结论：本次parent、child和四个预选候选的Torch CPU缓存后PRICE验证全部通过；身份、双parent预算、保护条件及内存恢复记录相互一致。** 它补充真实Torch算子验证，不是完整encoder/ACT前向，不增加独立数据，也不证明准确率或NDU收益提升。

## 1. 身份和执行绑定

| 对象 | SHA256 |
|---|---|
| `native_cached_price.py` | `63e959349ea243f4816dd03e7ccb27945f55b97aa191531a25a5d3af7d06381b` |
| `PROTOCOL.declared.public.json` | `eec65634fc6bc990adc9665b59657fea9e3503e44328688d43bc13d9b7b3d758` |
| `RESULT.public.json` | `a14301db83cce150c6323f3914e4ce878fd3f4670e5b1ed54cd6fb77205bed66` |
| `EXECUTION.public.json` | `0868622fa48e5ef002066bdc7e45c972c138a60f0392e974708c058f5401a8d3` |

RESULT为43,743字节，status=`PASS_DECLARED_CPU_CACHE_VALIDATION`，四候选通过、零失败。执行回执的源/协议摘要一致，job `1a2c4d9fd56-49c7-1c558` 为succeeded、exit0、完整且durable、未截断；stdout长度与RESULT相同。回执保留了rocSHMEM/libnuma的stderr提示，没有将stderr误写为空。

结果同时绑定原24臂RESULT `8add76801ad51ce2dae34e3a9ad231a2c6da242b9abbbde0b7a6304ddc783294`、458项binding audit、部署模型源及实际执行的RowLoRALinear AST摘要。旧试验没有因此被覆盖。

## 2. 源码契约检查

- 原24臂结果、父子adapter、模型源、base/feature manifest和CPU输入均固定SHA。四候选按方法、保护、seed唯一匹配旧记录，并固定实际文件SHA；没有按这次Torch表现重新选seed。
- 候选须与child有相同safetensors布局，除 `model.scorer.3.A` 外全部字节相同；父子A1/B1/A3/B3与捕获参数核对，base相同，训练行及PRICE输入ID按序匹配。
- 从post-LayerNorm缓存按原 `[1,7,768]` 形状执行pinned RowLoRALinear类AST、Torch exact GELU、第二读出和mask，没有导入完整laya模块或运行encoder。
- 范数同时相对原历史捕获F32 parent及Torch CPU重建的同一parent检查，固定ACT花费计入，没有重新以child为球心分配预算。
- 恢复copy原A3值并重放，逐位对比CPU child的h3/logits；没有用加减delta冒充恢复。

六配置指parent、child与四个预选候选，四次inverse重放另计。320次缓存后完整PRICE行前向等于 `(6+4)×32`，192次原h3上的head-only行前向等于 `6×32`；不是512次完整模型或独立样本。

## 3. 实际数值

两个基线的h3最大误差均为 `2.6702880859375e−5`，logit最大误差均为 `7.3909759521484375e−6`，分别小于冻结的 `5e−5`、`2e−5` 门；各32个argmax均与原capture一致。parent/child的有效W1及W3与捕获权重的最大差均为0，本次两种parent范数参考因此相同。

| 配置 | raw CE | raw Brier | 命中 |
|---|---:|---:|---:|
| 历史parent | 2.352705808323 | 0.983678772306 | 1/32 |
| 当前child | 2.350429229212 | 0.982978880512 | 1/32 |
| 无保护direct | 2.339325303287 | 0.979593781620 | 1/32 |
| 无保护NSGD-square seed0 | 2.339326301906 | 0.979594798082 | 1/32 |
| 有保护direct | 2.350407110468 | 0.982967955944 | 1/32 |
| 有保护NSGD-square seed0 | 2.350408275146 | 0.982968958313 | 1/32 |

指标来自实际CPU F32 logits，再以Torch F64算softmax/CE/Brier，未使用生产calibration。四候选相对旧NumPy结果的CE绝对差最多 `2.2668341914666712e−7`，Brier最多 `2.0599080607919262e−7`，均小于冻结 `5e−5` 门。不能把这些浮点微差或seed0直接与NSGD全种子平均混用来声称方法统计优势。

四候选head最大相对parent L2为 `0.004999995986008047`，global最大为 `0.00033338522048772227`，分别在原 `0.005`、`0.0025` 预算内；两个parent参考门均过。有保护direct和NSGD的四行最大centered-logit漂移分别为 `3.0653817351122825e−7`、`1.7029898513598596e−7`，小于 `2e−6`。无保护候选不应用这一保护门，不能把其对应gate=true读成也满足同样漂移上限。

四候选h3均逐位等于CPU child，逆向恢复后logits摘要均回到child的 `d7ce859b7fc713e12fdc6ea3ac2b89a7d8ffecfa117c0a5dbe8bdabda4132946`；重组adapter均恢复原child SHA `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。输入候选文件未变。证明范围是本进程内该缓存链的恢复，不是生产事务/缓存/分布式发布全部回滚。

## 4. 资源与范围

Torch版本为已装 `2.13.0+rocm7.14.0`，实际tensor与算子为CPU，线程1，CUDA未初始化。cgroup峰值867,074,048字节，小于1GiB；OOM及OOM kill均0，进程峰值RSS716,869,632字节。计算主体wall约0.2018秒，含import总wall约1.9094秒，CPU约1.2447秒。新候选、新拟合、新观察、GPU、encoder及ACT前向、生产写入均为0。

源码可能在JSON写出FAIL后仍正常exit0；本次已检查实际总status和逐候选gate，未仅凭退出码认定通过。将来依赖或身份异常若发生在JSON写出前，应保留外层终态和stderr，不得当作未执行。

这次“完整缓存PRICE”只覆盖post-LayerNorm缓存后的打分链。原32行已参与TRAIN、测量、校准和选择，不是holdout；没有原GPU位级一致性、完整NDU、P&L或新泛化结论。有限候选的实际Torch通过也不证明整个可编辑域的native F32可达界；该范围与前述实数GELU排除推导必须继续分开。
