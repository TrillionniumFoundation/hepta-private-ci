# ASCII mask token 解码：保证、前提和实验边界

本实现增加一个独立生成动作。它不修改 Qwen 权重，也不覆盖已冻结的 96-input 自由生成 actor。旧 16-input pilot 的失败结果保留；新动作是否改善缺失字符准确率，必须由另行冻结、生成后评分的对照实验回答。

## 1. 接受的字节语言

给定长度为 n、0≤n≤63 的 printable-ASCII mask M。纯 FSA 允许空 mask，以明确终止的边界情形；现有 cohort 的入口另外要求 4≤n≤63，且满足 `current_caption_mask` 的奇偶位置规则。原 caption 没有字面下划线，故 mask 的下划线没有“已知下划线”的歧义。

第 i 个位置的集合为：可见位置只有 M[i] 这一字节；下划线位置允许 33..126 中除 95（下划线）以外的字节。这样，已知字母、标点与每个空格都必须精确保留，缺失位置不会新增空格、控制字符、非 ASCII 字符或下划线。合法输出语言是这些位置集合的笛卡尔积。

普通 token t 的已接纳字节串记为 B(t)，要求 1≤|B(t)|≤63。EOS 是独立的终止动作，不计入输出字节串；所有其他 special/added token 都被排除。

## 2. 转移及反向可达性

状态 p 表示已经提交的输出字节数，初值为 0。普通 token 只在下列条件全部成立时产生边：p+|B(t)|≤n，并且 B(t) 的每一个字节都属于其覆盖位置的集合。状态增加到 p+|B(t)|。

令 V[n]=true。按 p=n−1 到 0 的顺序定义 V[p]：存在一个合法普通 token 边，其后继状态的 V 为 true。实际提供给采样器的普通 token 必须同时满足合法边与后继 V=true。如果 V[0]=false，构造 FSA 就失败，不调用模型。达到 p=n 时只提供 EOS。

这项反向检查防止“局部看似匹配、余下长度无法用任何 token 完成”的路径。例如词表只有 2-byte 和 3-byte token，4-byte mask 不应在第一步选择 3-byte token。实际 Qwen admission 还要求每个允许/已知 ASCII 字节都有一个普通 one-byte token，包括空格；该充分条件保证所有合法 mask 都存在至少一条 token 路径。反向检查仍保留，不依赖该词表性质才能正确拒绝死路。

## 3. 字节正确性与终止界限

对实际提交的 token ID 序列作归纳。初始输出为空，p=0。每个普通转移检查其全部字节，因此新输出前缀仍满足前 p+|B(t)| 个 mask 位置，且 p 严格增加。状态更新只重放实际生成的 token ID，不依据采样前的意图或外部提供的位置。

每个普通 token 至少推进一字节，状态不能超过 n，所以普通 token 数最多 n。EOS 只能在 p=n 时出现，出现后不再允许任何 token。于是完整轨迹至多 n+1≤64 个 token，包括最后的 EOS。`complete` 重放整条轨迹，要求恰有终端 EOS，并再次核对全部字节；达到长度但缺 EOS、过早 EOS、EOS 后追加 token、超长或字节不匹配都失败。

这是允许转移图上的界限，不是对进程不被中断的保证。用于模型生成时，还必须满足：每步存在可采样的有限合法分数；batch=1、beam=1；生成预算至少 n+1；不启用其他会提前停止、强制 token 或先把全部合法 token 去掉的处理器。适配器固定这些条件，在合法分数为空或非有限时失败。资源超时、异常或取消不得被报告为完成；实际调用的尝试身份与未知成本仍由外层执行账本保留。

## 4. 为什么不能直接拼接任意单 token 的 UTF-8 解码

一般的 byte-level token 并不满足“分别 decode 再拼接等于一起 decode”。例如两个 token 分别携带 UTF-8 字节 C3 与 A9，单独解码可以产生 replacement character，而合并后是一个有效的非 ASCII 字符。任意使用单 token 的 `decode()` 结果作为 byte table 会丢失这一区别。

这里采用更窄的可验证前提。Tokenizers 0.21.4 的 ByteLevel decoder 先将 token 字符通过 GPT-2 byte alphabet 的逆映射还原为字节，再连接所有 token 的字节，最后执行 UTF-8 解码。我们只接纳每个字符都能通过该双射逆映射、且所得全部字节为 printable ASCII 的普通 token。此时每个字节本身就是完整的 ASCII/UTF-8 字符，连接不会跨 token 形成多字节字符，lossy UTF-8 分支也不会改变这些字节。因此，在 sole ByteLevel decoder 且关闭 cleanup 的前提下，整体 decode 等于 B(t1)…B(tk) 的 ASCII 解码。

Admission 必须检查精确 tokenizer 文件身份、live backend 的 decoder/词表/special-token 状态和固定库版本，排除 Sequence、Replace、Strip 等其他 decoder。全部 added tokens 都排除，避免其字符按 byte alphabet 被误解释。EOS 必须是已登记且 skip-special 后为空的终止 ID。

此外，实际加载的固定 tokenizer 必须逐个检查所有接纳 token 的单 token 解码，安排每个 token 参与有界拼接检查，并记录实际检查数量和身份。这些实测补充结构前提，不能用模拟 tokenizer 测试替代。每次完成时还比较实际整个 token 序列的 decode 与 FSA 连接字节；不一致就拒绝该输出，不能通过截断、替换或投影修补。

目前开发环境缺少固定 tokenizer 文件及 tokenizers 库。纯 FSA/模拟 admission 测试不代表实际 Qwen admission 已通过；该实测是后续执行前必须关闭的独立 gate。

## 5. 原始输出与概率解释

新动作返回通过验证的原始字节，不调用旧 `clean()`。旧函数会删除匹配的首尾引号；若引号属于已知字符，这会破坏本来合法的输出。同样，不使用 known-character projection 来伪造模型满足约束。

只在合法 token 上进行 temperature/top-k/top-p 采样改变了生成策略。它通常不等于原模型在“整串最终合法”事件下的全局条件分布，因为未来可完成概率没有作为 Doob 权重进入每一步。它也不保证 caption 语义正确，更不自动证明 NDU portfolio 最优。

对照实验应分别报告格式/已知字符/长度有效性、缺失字符准确率、完整 caption 正确率、实际调用与 token 成本。格式有效性是约束的设计结果，不能单独作为模型质量改进。新 cohort 的 scoring-only targets 不参与本实现、token 选择或参数调整。

## 6. 固定版本依据

- [Tokenizers v0.21.4 ByteLevel 实现](https://github.com/huggingface/tokenizers/blob/v0.21.4/tokenizers/src/pre_tokenizers/byte_level.rs)，已读取的 Git blob `8bc0f30af001bbbde065effec7b4927248d02e44`。其 byte alphabet 与 `decode_chain` 给出上述拼接前提。
- [Transformers v4.51.3 fast tokenizer](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/tokenization_utils_fast.py)，Git blob `54605dbb02f63aabfc7efb1f957e10462c62e609`。关闭 `clean_up_tokenization_spaces` 后返回底层 decoder 的文本。
- [Transformers v4.51.3 generation](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/generation/utils.py)，Git blob `95d211cd5e31d79d4c926f78452fb5662f5125cf`。自定义 logits processors 在 sampling warpers 之前合并；本适配依赖这个固定顺序，并禁用其他约束/停止机制。
- 固定 tokenizer 文件大小与 SHA 来自已经成功回收的 `continuation_runtime/generative_text_pilot_v2/MODEL_MANIFEST.json`；实际库版本来自同目录 `RUN_MANIFEST.json`。它们证明旧任务使用过这些原件，不替代新 admission 的逐 token 验证。
