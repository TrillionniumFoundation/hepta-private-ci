# HIA actor：实际机器码执行与 Root 独立复核

## 已完成的出口

固定原始模型和 240 条公开输入，原 HIA backend 生成 Linux x86-64 ELF，实际加载一次、调用 240 次。原 Reader 单独执行 1920 个 HEAD，全部 960 个分数和 240 个合法动作选择相同。Root 对完整原执行包作 201705 项校验，并以 BigInt 重新计算 768000 个仿射乘积；没有重跑 target、Reader 或训练。

最小合法动作间隔为 4093 个 Q24 tick，clip 为零。此包是原 baseline；其参数不同于随后完成的 guarded update。更新后参数复用同 ELF 的实际工作独立记录。

## 执行来源

| 阶段 | 原 H job | 结果 |
|---|---|---|
| materialize | 1a2b9c2b15e-49c7-194d | 109 文件、89 compile-only、零 import |
| emit | 1a2b9c37805-49c7-195a | 原 emit API 一次，原 compile API 一次 |
| native | 1a2b9c4abd2-49c7-196b | 一次 ELF load，240 次实际返回 |
| reference | 1a2b9c578f0-49c7-1978 | 原 Reader 1920 HEAD、240 mask selector |

四阶段均 H0、完整 durable 输出、双 EOF。所有原 request、start/status、21 个 read 响应及原双流在原执行包中；Root 逐页检查连续 offset、bytes_hex、seen=stored、无截断及完整流摘要。原 fingerprint 使用无损十进制字符串。

Core 两函数、16 blocks、446 ops；每行包括两段 384 维投影和 32 维控制量，四个动作共 3200 乘加。参数按 4×801 个 i64、小端输入按 800 个 i64 与 4 个合法位、输出按四分数与一个选择位组织。控制 bias 在第三个 RNE 内。Core 通过原直接机器码后端和 GNU ld 链接，没有插入 C 或 Rust 算子实现。

## 精确制品

| 制品 | 字节 | SHA256 |
|---|---:|---|
| ACTOR.so | 30152 | 5f8e536ab3fdf602b8f7c141afe44461e6702140ffe6cba2c5799cb73d545124 |
| ACTOR_OBJECT.o | 20136 | 0195854a61ee54dc001a9b43b1d6bbab70fea1476617f159b0af7bcb49e72ed2 |
| ACTOR_MACHINE_TEXT.bin | 18988 | acf9669da48fbeae13b9f71180ba39bcf9ed444f9750c5ff4293570d6cb3389b |

原执行包 blob 402a35807978cfad5c73fb91323d0ea505865f72，7643563 B，SHA256 12978f43093688a4f45f380f1985e7dafd2d91dac14512106eea7db2d23a0818；101 个成员包括全部 44 份原输出。外层源码包 blob e7149b21f11ca6a0901ddc05bdc5bdb496994a57，1630376 B，SHA256 e05cb21905e82ecb3b4be1f04a9d685fa7747491d1a0ae431c3d60c05e4283a3。

两个 ORIGINAL_*_ENVELOPE.json 的 original_utf8 保留原始全文；抽取后按所记字节数和 SHA256 校验。二进制成员按其 encoding 解码。原包里 root_final_acceptance=null 是原收取时状态，后续独立结论见 ROOT_ACTUAL_ACCEPTANCE.json；不回写历史原件。

## Root 具体复核

Root 核对全部 101 成员、109 个物化文件、96 个源码和 98 个固定 runtime 文件。原 93 个执行源保持相同；新增外层三源全文已审。原 materialization、所有阶段前后源码/metadata/runtime、43 个 selector 都相同。新加载的 stdlib 依原固定路径策略逐文件记下并读回。

独立复核读实际二进制中的 3204 个参数词、192000 个输入词、960 个合法位；检查每次 attempt/return、零 status、输入/参数/输出 guards。直接用固定模型和公开输入重算 RNE、bias、clip、score 和合法 selector，再与机器码输出、保存的原 Reader 输出逐项相接。验证源 ROOT_ACTUAL_VERIFY.js 与其独立工具 ARCHIVE_HELPERS.js 随包。其纯函数输入为原成员和已物化 payload，返回全部计数与执行身份；不调用模型或外部工具。

## 对方法论的含义

此结果补上了“固定数值 actor 能否真正由 HIA 执行并与既有 Reader 对齐”的实际环节。HIA 可以承接可审计的部署算子；本结果仍是单行注意力特化的固定 actor。性能优势、通用后端正确性、自然四模态生成和 Rust/Cell 默认启用需要各自的实际验收，不能由这 240 行推出。

本次实际阶段用时只作为有界执行记录，未做对照测速或把校验成本映射为 NDU 服务费用。旧 K256 的 181-query 证明不被继承。原 probe 的失败与最小修复历史保留在源码包中；没有关闭输入、source、runtime 或输出门。
