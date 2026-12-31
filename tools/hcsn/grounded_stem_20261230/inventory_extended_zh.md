# 整套注册测试与进程 CPU 对照

**通过 506 项，失败 0，错误 0，跳过 0。** [历史清单](unittest_inventory.tsv)的 449 个测试标识和分组全部保留。[本次增量](inventory_extended.tsv)含 57 个新增标识，其中 49 项因文件名不符合默认发现规则，[新增注册器](test_research_after_inventory.py)显式导入相应七个模块。另 6 项来自已有的 SGD 对话评估检查，两项来自新增的外部源根测试。此处 SGD 是 Schema-Guided Dialogue，未做梯度训练。

|范围|通过|
|---|---:|
|常规文件内 TestCase|330|
|额外注册模块 TestCase|116|
|单独注册函数|4|
|独立解释器中的上游 V11|56|

第一次运行缺少 HIA 组装器，实体测试没有接到权重。补上固定解释器和参数根后仍有一项语音回执被跳过。按[固定语音库和字体](organ_out_report.md)核对 0.2.4 的 wheel、共享库和 Noto 字体，原 401 项全部通过。随后独立 AST 清点仍发现 49 个遗漏。首次补注册时 3 个草稿测试需要通过命令行指定原有文件，入口改为传入 booking_reference.jsonl，保留原始 setUpClass 指纹校验。原发现脚本、449 项清单与原始测试不改。[最终摘要](inventory_extended.json)包含测试标识清单摘要。这里只是实现回归，不代表通过 506 个独立用户任务。

使用 Python 3.12.16、NumPy 2.3.5。取 [同一 Hepta 提交](https://github.com/TrillionniumFoundation/Hepta/tree/809f3523b585a33f2229db941de052cce9b35be8) 的完整解释器与组装器，不能只取 26 件推理文件。按 [原文](UNITTEST_REPLAY_ZH.md)准备变量，运行当前注册器后对比以下两份文件。V11 由独立进程从其 49 个固定文件装载。

```sh
python3 -sB -m "$pkg.check_unittest_inventory" --v11 "$V11" --output "$OUT"
cmp "$OUT/unittest_inventory.tsv" "$src/inventory_extended.tsv"
cmp "$OUT/unittest_summary.json" "$src/inventory_extended.json"
```

## 固定关联记忆的独立效率检查

在相同的当前进程配置下运行[关联记忆对照](knowledge_attention_zh.md)的 Node 入口。准确率 JSON 与原 V8 逐值相等，序列化缩进不同。下表列 [Node 24.24.0 的 7 轮中位数](knowledge_attention_node.json)，单位为每问微秒，使用已给 32 维地址码的 77 列读出。各方法都有预热和校验和。进程 CPU 会计入线程活动，结果依赖实现与环境。

|读出|墙钟|CPU|
|---|---:|---:|
|直接寻址|0.196|0.196|
|最近邻|41.570|41.600|
|解析冷态 HCSN|129.315|129.350|
|标准缩放单头注意力|141.914|141.950|
|β=24 单头注意力|141.733|141.933|
|β=24 概率量化为八位|142.609|142.667|

HCSN 在该次计时略快于锐化单头，两种读出都能恢复标准输入。直接表明显更快。HCSN 采用内积响应预计算，没有执行完整 24 层。此处没有测整网 Transformer，未得到通用速度、任务质量或能耗优势。不同执行器绝对耗时相差甚大，不能用一个执行器的分子除另一个的分母。

```sh
node knowledge_attention_bench.cjs verify
node knowledge_attention_bench.cjs time
```
