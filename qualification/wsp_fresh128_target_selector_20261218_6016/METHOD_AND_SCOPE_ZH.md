# fresh128 的完整目标闭包选择器

这是后续真实 H 提取之前的有界保存证据处理。目标已由上级固定：17 个缺口世界用现有 SQ 完整策略，其余 111 个世界用原 BP4；不比较 S 与 SQ 的新价值来选模式，不修改任何动作，不执行 Actor、head、H、价值 DP、Boolean viability、优化器或新世界采样。

## 数据与明确的独立平台

直接读取本地已经完成逐块、全档及 353 个内文件 SHA 校验的原 fresh128 私有外 ZIP，其内嵌的原 ZIP 为 18,125,986 B，SHA `1c8a0394d047e56c602a5e319ecb9f1b8af12ca399821c39ea4bffc26a9511ee`。本次执行重新核外档、内档、原总清单、128 个世界 tar 以及每世界 5 个内容文件。不会展开大型归档，也不从 desktop 下载重复数据。

selector 使用已冻结的本地 Python 3.12.16 stdlib 平台。NPY/NPZ 的字节解析复用已经合格的 `phase2_codec.py` 与 `io_support.py` 原文，只调用 NPY 和 ZIP 解码功能。BP4 动作从原 uint8 保存数组读取，masks 与原 JSON Boolean 字节逐项一致，并核所有动作合法；既有原 Actor 的 first-argmax 资格由输入 SHA 继承，不再次重算 56,392 行 head、BLAS、整数 dot 或全 saved-score argmax。

此解码平台不是原 Actor 数值平台的迁移。后续真实捕获必须回到原 desktop Python 3.12.3 / NumPy 2.3.5 / BLAS images / FE_TONEAREST / affinity 0–47 合同，另行冻结和执行。

## 支持遍历与冻结输出

对 111 个 BP4 世界，每个 law 从原 root 出发，按原完整 BP4 动作沿 p>0 的边遍历；两个 law 分开，最后取集合并集。每条被访问的 continuation row 检查原有限非负概率、正总质量、费用范围及严格增时 DAG 子节点。原概率归一化不改变正支持；该步骤不计算占用概率或价值。未访问的图行直接沿用原整个文件的既有验证，不声称重新验证全部图行。

17 个 SQ 世界直接复用原 viability 已冻结的两种 law 闭包与完整动作字节，按原 policy/closure/世界图 SHA 相互绑定，不重复这 34 个支持遍历或 44 次 value DP。两个条件在本次 17 世界上曾经支持相同，不将这个结论外推到其他 111 个世界。

执行将原子保存 128 个完整目标动作向量、逐 law 闭包、去重后的 world/state/action/mask/tick selector、原世界与 FULL_FORWARD 内文件 SHA、完整世界顺序和拼接策略 SHA。136 行 SQ 子集必须精确保持。其余 111 行数由保存图的确定性遍历给出；全部数量及 selector 先冻结，再允许未来 H 提取。旧 design161 的 π* 1,387 行只引用原已合格 NPZ，不在本 selector 中重读或计算。

对于每个 law，若新共享 head 在目标策略的完整根闭包上逐状态实现目标动作，则从根归纳可得路径分布与回报完全相同。故这组约束同时允许 17 个 SQ 根继承包络保证、其余 111 根保持原 BP4、旧161继承 π*。这些都是以后真实权重满足全部动作要求之后的条件结论；selector 不证明共享 Q147 可行。

## 预算与失败处理

- 一次本地执行，单进程 CPU0，hard CPU 30 秒、wall 60 秒、AS 512 MiB；没有自动重试。
- 128 个原世界、56,392 状态，单世界最大 1,035；17 SQ / 111 BP4 固定。
- 新 BP4 正支持遍历恰好 222 次；支持状态访问上限 97,894，边访问上限 122,262。实际次数另存。
- 原 SQ 闭包复用 17 份、136 个不同 world/state；policy 向量材料化 128 份、56,392 个动作 word，不作新的逐状态选择。
- 逐世界原 root floor 只代入原精确分数，256 次一致性检查；其他 111 个 BP4 根必须仍对两个原 law 均满足 floor。没有新价值递推。
- 新 Actor/head/H、value DP、Boolean viability、optimizer/backward、native、entropy/world、weight edit 全为 0。

如果文件身份、schema、预算或已声明条件失败，保留 claim、已写结果/计数/异常，不自动放宽范围、修改策略或更换运行身份。源码与输入清单已经可以静态审阅，当前尚未启动本选择器。
