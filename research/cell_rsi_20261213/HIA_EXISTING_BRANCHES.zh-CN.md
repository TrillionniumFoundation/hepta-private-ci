# 已有 HIA 分支证据与本轮数值增量

本轮主线清点的固定基线没有 tracked `.hia` / `.hepta` 文件；这不表示整个仓库
没有 HIA 工作。下面两条未合并分支必须与主线、与本轮新执行分别说明。
本文件读取固定 GitHub README 的实际内容，并沿用其中对原资格结果的限定，
没有重跑这些历史 workflow 或将它们的测试数量加入本轮测试总数。

## 1. 产品 helper 的 opt-in 接入分支

对象：`integration/hia-native-closure-20261205-2c241863`，固定提交
`84bd4e794cc0a95d8a3caed2eaee9ad65b16d360`。
[原 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/84bd4e794cc0a95d8a3caed2eaee9ad65b16d360/hia/README.md)
的 Git blob 为 `00acd6bc45d084f9724a6b802e2d119074dbc8db`。

该分支报告 40 个 build modules：37 个 opt-in caller kernels 与 3 个保留 oracle。
其中包括输出文本截断等确定性 helper；其数量是构建成员数，不能作为整产品
迁移完成度。README 明确保留默认 Rust dispatch，并将 15 个产品能力组全部
列为未闭合：13 pending、2 partial。

报告同时记录了原 workflow 的通过项、失败项、旧/新依赖域及原始测试的区别。
不能只引用新增 helper 的通过数量，就忽略整体 workflow 失败、默认安装路径、
目标平台与全产品行为等尚未闭合项。它的编译器固定到 Hepta
`0de5657a80f96b138525ac7ee9ce11712a83a10d`，不是本轮数值试验复用的编译器身份。

## 2. 已有真实 64D CellHead 跨运行时结果

对象：`research/hia-native64-results-20261201-d965`，固定提交
`a172fbb2e91f340d9e0fc2505a2c8a9c2a61bf1e`。
[原结果 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a172fbb2e91f340d9e0fc2505a2c8a9c2a61bf1e/qualification/hia-native64-results-20261201/README.md)
的 Git blob 为 `d1710e84da3cd7f8cc5325de101909fb6f695165`。

历史结果包含 GitHub Actions 和 ai395 两次执行，使用原 Rust codec、shared encoder
owner、完整 head evaluation，以及真实 HIA scalar/buffer 程序。两个 head 为已训练的
64-feature、10-action parent/child；输入是既有 parent125 训练数据的前 64 行，未使用
最终确认数据。每次历史执行的原 Rust 测试为 239 passed、0 skipped。
以上是该固定历史报告的结果，本轮未重跑，也不与本轮 17 项研究源码测试相加。

这已经证明特定真实 head 的数值可移植，不能再把新的 head 工作称为首次原生 HIA
CellHead。原资格的 64D 前缀和界小于 i64::MAX，但 README 明确没有覆盖更宽的
Rust 输入域。其 late negative-uncertainty trap 发生前，前 11 个输出 word 已写入；
整个 batch 被拒绝，部分字节只作诊断，原协议并未承诺事务回滚。这是当时明确的
失败语义，不应倒称为违反它原先没有作出的承诺。

历史 HIA 没有显示快于原 Rust；计时范围不同，原作者没有给出跨语言加速倍率。
减少 FFI 次数和复用一个 kernel 是较窄的已观察收益，不能等同于推理或训练加速。
历史模型身份认证在 ingress，数值 kernel 自身不认证模型；生产 authority、runtime
adoption、整模型等价和统计加速仍未成立。

## 3. 本轮工作与这些结果的关系

本轮已完成 Q24 three-factor plasticity 子核及固定八字节 IO 展开的有限优化。
具体新增执行见 [数值资格](hia/README.md)及[原生性能结果](hia_performance/README.md)。
这两项复用经过 hash 复核的编译器二进制，而非在本轮重建整个编译器。
其源码/工具链身份与上述产品 helper 分支不同，不能继承对方的 build qualification。

本轮 `CellHeadV1.evaluate` 数值移植针对两个明确的新目标：

- 保持当前主线数值合同的全部宽度 1–4096、动作数 1–16，以及输入/参数的 ±8Q
  范围；以商余累积精确实现原 Rust 的 i128 累加后单次趋零除法，避免把域缩到 64D。
- 对新的 owned-buffer ABI 完整预验证，并先验证全部输出，再写结果；输入非法或
  输出域拒绝时整 frame 不变。这是新 ABI 的承诺，不是悄悄更改历史 ABI。

身份、generation、encoder 绑定、cell membership、action digest、owner 采用与
真实任务收益仍由对应层单独验收。即使新数值域通过，也不能借用旧完整 owner
测试来宣称当前完整 owner 已通过；同样不能把旧训练权重的回归计算计作新学习。

本文件最初形成时，新 head 资格尚未执行；随后源码与 corpus 在 `d4669b4` 冻结，
558 项实际原生资格通过。环境丢失后的同源复现另在 `f26c0d1` 登记，完整证据
及首次工具回执分别保留于[新 head 结果](hia_head/RESULTS.zh-CN.md)。数学域证明
和有限测试共同支持数值增量，不扩大为完整 owner 或生产采用声明。

另一次[舍入优化](hia_rounding/RESULTS.zh-CN.md)在保持 2,274 项资格的同时消除
IDIV，但整体耗时结果混合且有明显调度波动，未得到稳定整体提速结论。
