# GPT‑2 输入对照

[固定前缀](PREFIXES.json)以目标字节数为准，sha 为原始字节摘要，ids 为小端 32 位无符号词项序列摘要。全部二十个前缀与[Hepta 端](../joint_context_adapter/prefixes.json)的输入身份相同。[独立 BPE](codec.py)用 Python Unicode 类别划分完整文本，在每段内按冻结的词表和归并优先级迭代。对每个前缀另用 Hugging Face tokenizers 0.21.4 的 ByteLevelBPETokenizer 比对，词项逐个相同，按词项展开的原始字节全等。只验证这些输入，不能从这批词的相等推断全部 Unicode 的分组等价。

prose 的 4096 字节前缀恰好在一个 UTF‑8 字符中间截断。两条路径均在最长合法 UTF‑8 前缀上执行分词，将残余的一个字节作为独立字节词项。没有用后续字节补齐或用替换符覆盖。此规则是本文对不完整编码的约定。其余 19 条均为完整 UTF‑8。

词表和归并表见[固定版本](https://huggingface.co/openai-community/gpt2/tree/607a30d783dfa663caf39e06633721c8d4cfcd7e)。原版算法参见 [OpenAI encoder](https://github.com/openai/gpt-2/blob/master/src/encoder.py)。环境使用 Python 3.12.3，tokenizers Linux x86‑64 cp39-abi3 轮子的 SHA256 为 51b7eabb104f46c1c50b486520555715457ae833d5aee9ff6ae853d1130506ff。把 tokenizers 置于模型目录的 tok 子目录或装入运行环境。STREAMS 目录使用 Hepta 侧同名的五份原始 .bytes 文件。

~~~sh
python3 -IB codec.py "$MODEL" "$STREAMS" ../joint_context_adapter/prefixes.json "$CHECK"
cmp "$CHECK" PREFIXES.json
~~~

每流 8192 字节在 c、xml、standard、prose、switch 上分别编码为 3453、3884、2939、3240、3683 个 token。只统计目标总数，不含首部 50256 和上下文重叠。这些结果是输入资格，不是 Transformer 质量评价。
