# 固定有限 guide 引导真实 Qwen 生成

本次保持 Qwen3-0.6B checkpoint、96 个原输入、提示模板、
`enable_thinking=False`、每个 packet 的原种子、temperature 0.7、
top-k 20、top-p 0.8 不变。三个已冻结 guide 为 initial、conditional_nll、
ndu。按 packet 外层、guide 内层各调用一次，共 288 次；不做训练或参数搜索。

三个原 NPZ 共 1,383,856 字节，超过执行源包容量。actor 从固定公开提交
[53a308e7b77ea84581386e368d7fc5e5c1cbf24d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/53a308e7b77ea84581386e368d7fc5e5c1cbf24d)
下载原件，核验文件大小、SHA、float64 数组形状和数组字节 SHA。
`PUBLIC_GUIDE_DOWNLOAD_CHECK.json` 记录匿名下载与原件逐字节相等。
没有使用私有 Library URL。

源与方案在执行前发布到
[449c5791a3d40e72d1f8233de2fe24b052ce990d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/449c5791a3d40e72d1f8233de2fe24b052ce990d)。
源 85,203 字节，SHA-256
`4d5e68da1ae3a2d70647915e61f2a1ce2f9a84ad622e78280daa47e4158b26f4`；
PLAN SHA-256
`3ff772f0a43ab59a6f94373ec879615751ee2fbeb96be15ffb6888d695473547`。

## 前瞻公式与边界

对公开 mask 的允许字符集合 A_t，有限二阶模型满足：

\[
h_n(a,b)=1,\qquad h_t(a,b)=\sum_{c\in A_t}p_\psi(c\mid a,b)h_{t+1}(b,c).
\]

已知字符保留真实转移概率。缺失位置遵守非空格、非下划线的原约束。
实现直接在 log-space 对可达上下文做 backward，保留绝对尺度。

候选 token 消费 m 个原始字节，逐字节更新 last2 状态。先经过 FSA 合法性
检查，再把 `T*log h(next_position,next_context)` 加到 Qwen logits；
原 temperature warper 除以 T 后，log h 系数为 1。不同 token 可跨越不同
字节数，不能直接比较逐层归一化 beta。末端 h=1，EOS 的 log bias 为零。

[GeLaTo](https://proceedings.mlr.press/v202/zhang23g.html) 提出了用可处理概率模型
引导自回归语言生成；
[Ctrl-G](https://arxiv.org/abs/2406.13892) 结合语言模型、HMM 和 DFA 控制生成。
本实验借鉴这种结构，但这里的 guide 没有从 Qwen distill。
其 h 对有限模型精确，对 Qwen 是近似。后续 top-k/top-p 也属于混合采样器。
不宣称精确 Qwen Doob 变换、上述论文完整复现、端到端神经 NDU 训练，
也不预先宣称优于有限模型。

详细数学定义与独立复核见 `INDEPENDENT_MATH_REVIEW_ZH.md`。
八个小模型行为测试、独立 49-prefix 枚举和三 guide×96 mask 的参考 log partition
检查已通过。288 组参考最大误差为 2.842170943040401e-14。
实际 Torch guidance gate 与 tokenizer admission 在云端、权重下载之前执行。

## 计时、失败和复核

每次保留原始 output tokens/text、同步 generation wall 和 preparation wall。
lookahead preparation 是 preparation 的子集，processor wall 是 generation
的子集，不能重复加总。共享 guide 下载/加载、模型加载和 archive 费用另留记录。

JSON checkpoint 原子替换。开始创建有效 archive，每 12 次完整调用刷新，
结束时再完整刷新。硬中断时 archive 可能落后于最新单文件 checkpoint；
保留两者，不把未知 GPU 费用记零，不填造缺少输出，不隐藏重跑。
固定 600 秒是 ceiling。5352 是当前 288 次输出新 token 的总硬上界。

`verify_originals.py` 独立核对原件身份、固定模型、288 个调用身份、
token→字节重构、配置和计时。它用另一套 probability-space forward-scaled
backward 恢复 suffix scales，核对实际 prefix 与选中 token 的绝对 log h。
两项额外 reference 测试也通过，总计十项本地测试。冻结 actor 不因这些验证改动。

全部输入此前已评分，本轮所有比较均为 development。执行侧不读取 targets。
语义评分另由目标侧进行；其细则明确标注 pre-read，不能声称都在首次生成前冻结。
只有完整 288 次才进入完整三臂比较，失败或超时先保留原始诊断。
