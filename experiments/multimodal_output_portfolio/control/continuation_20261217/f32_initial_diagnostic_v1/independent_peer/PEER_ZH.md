# 八训练初态 F32 诊断：独立静态接口与整数 RNE 审阅

结论：修后 SOURCE 7a879017dabaab625b031358c9626430c4684153 的声明诊断范围内，未见剩余静态数学/接线阻断。全文读原 304 行及修后 309 行，通过三处唯一替换正反恢复原字；合同 a2939ea8d116913c416c615687dd62afac729e2f、INPUT d3f3ca468f55d7e1e8171ce39ea5cdb131e44d80、PROCESS 32094312e5cf3723adbbc60a1c585d280f1ff922、预算 7139e628cbdd34406e59a2185b2eafd0743fe5ba 已全文取回。没有执行或解析为 AST 此源，也没有模型/整数参考程序运行。

1. 原 M281650 initial 为四次 linear→tanh→mask，再 cat。原 Tae8ae 的 build_tree_text_memory 由 torch.no_grad 装饰。旧 a145 虽 freeze 参数，默认 grad mode 仍不能声称复制调用上下文；该预运行缺陷保留。修后 root 块明确 no_grad、记录 false、检查退出恢复原状态。loader 前仍默认 enabled；新 RNE 段与调度原字未变。
2. 32 次 affine 与 32 次 tanh、各 128 标量的数量由 8×4 固定循环得到；完整 677d checkpoint 双 loader、前后完整字节核，8 个训练 embedding 与四个全一 mask，未调用 head/policy/advance/encoder/CE/initializer/autograd/update。模块装载本身会执行既有定义及依赖导入；不得把“零模型 forward”扩写为“没有模块导入”。
3. finite_integer 对 normal 使用 (2^23+fraction)·2^(exponent−1)，subnormal 使用 fraction，单位都是 2^-149。128 个精确 affine 为 N·2^-298，各 768 乘积再加 Ib·2^149；有限 F32 输入通用 |N|<2^564 独立整数界成立，98,304 个乘积计数正确。
4. k=floor(log2|N|) 的分支实际用 bit_length，不调用实数 log：k<172 为 subnormal，按 2^149 缩放 RNE；舍入到 2^23 的编码自然成为最小 normal。正常分支保留 24 位、奇偶处理半格、进位后更新指数；达到 2^128−2^103 的溢出半格向 infinity。N=0 约定 +0，非零下溢保留 sign，正负最小 subnormal 半格按偶数零处理。NaN/Inf 输入拒绝，不做 DAZ/FTZ。
5. 该 reference 是精确实数点积加 bias 后的一次 RNE，不是 TF.linear、分段求和或历史 BLAS 的模拟器。实际 affine 与此参考不同本身不构成错误或候选接受失败；不同环境的线性/非线性归因仍需各自实际中间词。
6. 14 个输入声明合 3,472,947 B，25 个输出 cap 合 4,560,012 B，小于 8 MiB 总门。PROCESS 与预算逐字段相同：60 秒、1 GiB cgroup、CPU100、nice15；源有40CPU/50wall work、45/46CPU硬门、55秒出版 alarm。前后 cgroup 实际被读取，RLIMIT_AS 明确只是观察。不能把这些准备参数当作已观测环境或已成功物化。
7. 新源明确省略原 codec admission、树间工作和分配历史，虽同算子顺序也不声称重放整进程。库映射、线程/精度 getter 是观察，不是完整二进制哈希或具体 kernel 证明。所有结果仍未观察；不可从此 peer 推断 root 字节相同、后端根因或训练通过。
8. 本 peer 对源/请求/声明边界与整数代数负责；没有重新从远端物化 14 私有输入、执行原 loader/32 calls、验证可用 RSS/时限或重放完整旧媒体。已封 35 项纯文本/JSON/整数恒等式核，旧 a145 负史与精确 delta 4fae45fc32a9e9b4e5c9783f6e4f8a7b6e22a0d6 保留。
