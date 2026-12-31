# 六段物理页到主线公共编码入口

本次把第 34 层恢复的笔迹和等差系数交给主线 Rust 的 MultimodalStemProjectionV1，再用 SharedEncoderOwnerV1 对同一份不可变向量做一次分发。执行发生在本地独立构建中，使用主线实现的投影、摘要、缺失掩码、向量检查及共享对象。**七个接收标识只验证分发，尚未运行七个有权限的业务内核。** 共享驱动本次只透传已经算好的向量。外部动作次数为零。

## 固定源与输入契约

本次通过 GitHub 目录接口逐个核对 [主线 0593e21](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0593e217e6ef44e016a7bd5d05d86484bfc4c312/codex-rs) 的五个源码目录，与上次 [97 件文件清单](../neuron_consumer/SOURCE.json)逐条比较。共 1,199,656 字节，长度和 Git 对象全部一致。复算时取公开原件，按真实字节数和 Git 对象再校验。构建沿用新建的三包测试清单及 [Cargo.lock](../neuron_consumer/Cargo.lock)，未修改上游 97 份 Rust 源码。不能由此推出完整服务或所有依赖也没有变化。

- [多模态投影](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0593e217e6ef44e016a7bd5d05d86484bfc4c312/codex-rs/hepta-neuron/src/multimodal_stem.rs)每个投影最多 4,096 输入、1,024 输出、262,144 个参数。至多 32 路，含掩码的总输出宽度至多 4,096。权重、输入、输出使用有符号 Q24，绝对值不超过 8 个单位。采用 i128 累加，除法向零截断。一个 2,560 × 2,560 的 F32 页无法直接装成这个接口的投影。
- [共享编码器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0593e217e6ef44e016a7bd5d05d86484bfc4c312/codex-rs/hepta-neuron/src/shared_encoder.rs)每次核对请求、输入、版本、接收标识和产出。只允许批内已声明标识读取向量。这里没有赋予这些标识额外权限。
- [细胞核与检查点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0593e217e6ef44e016a7bd5d05d86484bfc4c312/codex-rs/hepta-neuron/src/cell_kernel.rs)使用 sealed trait，外部传入任意字节不能直接充当可部署核。[角色](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0593e217e6ef44e016a7bd5d05d86484bfc4c312/codex-rs/hepta-neuron/src/cell_role.rs)按七个家族分别匹配能力、作用域和度量。[状态持有者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0593e217e6ef44e016a7bd5d05d86484bfc4c312/codex-rs/hepta-neuron/src/cell_owner.rs)和[带类型的分裂](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0593e217e6ef44e016a7bd5d05d86484bfc4c312/codex-rs/hepta-neuron/src/cell_split_typed.rs)另行管理前沿、日志和后代。本目录没有走生产发布或分裂接口。

## 编译关系

[Python 端](reproduce.py)从完整页恢复系数，仅编译两种载荷的三个投影。[Rust 端](driver.rs)不接收图像标签、任务参考或预先算好的判定。每份图像的归一、几何解码、拓扑和双状态特征仍由宿主产生。图像与数列是同批测试中的并列输入，未宣称两者融合后改善准确率。

|投影|实际输入|输出|来源|
|---|---:|---:|---|
|stroke|384|198|手写几何展开的 Q24 双状态键|
|holes|9|10|九类拓扑计数及偏置|
|series|2|128|第 1 至 64 项及前缀的直接系数|

共 76,714 个仿射参数，含 336 个零偏置。尾部再加三路缺失掩码，总长 339。两路视觉投影是同一幅图的两种表示，不算独立传感器。笔迹得分取每类各键的最大值再合并偏置。原 Python 点积保留 Q48 的整数分子，当前 Rust 接口先截成 Q24。即使实测没有判定翻转，两者在门限附近也可能不同。

对整数首项 $a$ 和公差 $d$，限制两者绝对值不超过 999。输入除以 1,024，权重除以 256。第 $n$ 项的系数为 $(1,n-1)$，前缀为 $(n,n(n-1)/2)$，逐项从实际页读取。最大系数为 $2016/256=7.875$，最大绝对输出不超过 $2080\times999/262144<8$。两个分母均为二的幂，输出 Q24 整数恰为目标整数的 64 倍。独立计算按逐项加法核对，覆盖正负公差和边界。不能直接把超范围输入截断后沿用此保证。

## 实测

[结果](RESULTS.json)共 2,008 次有效投影与分发。包括 2,000 张既有图、七种非空模态组合和一次全零但在场的输入。另有全缺失输入按设计拒绝。每次验证七个接收标识指向同一段内存。未登记标识均得不到向量。2,005 次有数列输入，共核对 256,640 个输出。Python 用另一实现核对全部 Q24 数、清单、源以及最终摘要。原生编译和从空目录独立重建的报告逐字节一致。

|UCI 复验|正确|错误|拒答|对上一个读头的判定变化|
|---|---:|---:|---:|---:|
|开发 500|411|33|56|0|
|行级留出 1,500|1,205|130|165|0|

来源为 R. Duin 的 [Multiple Features](https://doi.org/10.24432/C5HC70)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。仅用 mfeat-pix，重排、归一、投影和统计。四个跨分区相同图形及去重细节见[首次结果](../joint_external/README_ZH.md)。本次只复验同一数据上的实现迁移。首批单独核对了来源改位、过期代次、清单错配、重复模态、共享输入改位和重复接收端，均被拒。新参数未更新投影标识会在构造时被拒。所有输入重排的审查限于代码实际测试的情形。

## 复验

先按 [六段物理页](../joint_patch/six.py) 生成 W/binding/chain34.u8，按[视觉系数](../joint_coeff/README_ZH.md) 准备公开归档。ROOT 是含 codex-rs 的上述提交源码根。Python 3.12、NumPy 2.3.5、Pillow 10.2.0、Rust 1.95、离线 Cargo 依赖。当前目录执行，算子与校验程序仅在临时构建目录中写入。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -IB reproduce.py "$W" "$ROOT" > result.local.json
cmp result.local.json RESULTS.json
```
