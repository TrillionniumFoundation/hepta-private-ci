# 真实小随机 Qwen3 的 CPU 接口资格已通过

在 [284a3f3a1845e7b03062aab2bdc3801dcfb31c7e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/284a3f3a1845e7b03062aab2bdc3801dcfb31c7e) 先发布五份协议与源码后，只执行了一次冻结资格。原 `tensor_checks.verify()` 的完整 CPU 调用通过；两层小随机真实 Qwen3 的 float32、float16 扩展检查也均通过。没有改源、放宽容差、换 seed、覆写失败或重试原云任务。

原始 `RESULT.json` 为 540,055 字节，SHA-256 `99aeac781a563719b281986aea3e3155b282996c422100c3cfad76e16cc3f743`。因现有仓库单 blob 上限为 512,000 字节，公开保存为 [RESULT.json.gz](execution_v1/RESULT.json.gz)。它使用 mtime=0、无原文件名的确定性 gzip；解压后与私有运行原件逐字节相同，没有路径替换或数值修改。事件日志、stdout 和 stderr 也保留原始身份。[派生 SUMMARY.json](SUMMARY.json)仅从这些文件读取摘要，没有新增模型调用。

## 实际执行范围

原生产门包含一个词表 8、hidden 8、单层真实 `Qwen3ForCausalLM` 的采样与反向传播检查。本次原样调用该函数，包括原初始化、两个 fresh-Adam 常奖励检查、非零 teacher 更新、LOO 系数和 Qwen 增量 sampler/score 检查。它返回 `passed=true`，其中真实 Qwen 路径 1 条、backbone forward 3 次。这个结果是新的 CPU 资格，原云请求在其 CUDA 环境中的历史执行仍没有因此被证明。

扩展部分使用真实 Transformers 4.51.3 的 `Qwen3ForCausalLM`，配置为词表 12、hidden 16、两层、两个 query head、一个 KV head、head dimension 8，eager attention、无 sliding window。每个模型连同原 rank-4 adapter 共 5,216 参数，A/B 共 112 个可训练坐标。模型分别以固定 seed 随机初始化，再转换为 CPU float32 或 float16；没有加载公共权重。

| 检查 | float32 | float16 |
| --- | ---: | ---: |
| 固定完整路径 | 4 | 4 |
| 原生产 sampler 路径 | 4 | 4 |
| 实际 Qwen backbone forward | 84 | 84 |
| 数值对照组 | 126 | 126 |
| 最大绝对对照差 | 4.76837158203125e-7 | 4.656612873077393e-10 |
| 最大冻结容差比 | 0.06600277188019851 | 1.1346702246064005e-6 |
| 最大梯度相对 L2 差 | 1.4502858178902023e-7 | 0 |
| same-logits 分数误差 | 0 | 0 |
| 同 cached-prefix 重放分数误差 | 0 | 0 |

冻结协议和种子的一次实际运行得到 **252 组数值对照**，全部通过。连同原门，共执行 **171 次真实小随机 Qwen3 前向**。两种 dtype 各自比较同一权重的 cached 与完整前缀执行路径；这里的误差差异不是两种精度之间的模型准确率比较，也不能推出 float16 在一般输入上更精确。

表格 dtype 指 backbone / KV cache 的 dtype。float16 列采用 backbone/cache 半精度执行，adapter A/B 与 `hidden.float()` 后的 adapter 计算仍为 float32，路径分数使用 float64 log-softmax；表中梯度差比较的是这两条混合精度实现的 A/B 梯度，不是全链路 float16 反向传播资格。

## 新闭合的接口证据

生产侧直接调用原 `frozen_feature`、`canonical_features`、`teacher_path_logq`、`rollout` 和 `committed_path_logq`。对照侧调用真实 Qwen3 CausalLM 的完整前缀、`use_cache=False` 和完整输出头，然后独立选择 FSA 合法 logits 并计算完整路径分数。没有替换模型方法、模拟 Qwen cache 或复刻 Transformer。

真实 `DynamicCache` 的每层 KV 形状、dtype、序列长度和对象身份符合固定协议。追加 token 后旧 KV 前缀精确保留，与一次性完整前缀产生的实际 cache 数值一致到冻结门槛。多字节 token 的字节推进与 token cache 长度分别核对；固定路径包含两种 EOS 和同一文本的不同分词路径。

实际 eager attention 张量的未来 key 权重为零，固定 key mask 的零位置权重为零，而同位置在全一 mask 阳性对照中严格为正。各行归一化；增加未来 token 不改变已有 prefix hidden 到冻结门槛。这覆盖本次固定单序列及 key-mask 对照，不是 padded batch 资格。

非零 A/B fixture 的路径梯度与完整前缀对照相符；未 admitted 的输出行梯度为零。所有原参数的字节身份、版本、梯度状态以及模型 buffers 均保持不变，adapter 在扩展检查期间也未更新，模型保持 eval 和 CPU 状态。

## 保留的警告与原生产 metadata

原 `tensor_checks.verify()` 的小随机 Qwen 使用其原默认配置，stderr 实际出现一条已安装库的 SDPA/sliding-window 警告，完整保存在 [stderr.log](execution_v1/stderr.log)。没有屏蔽警告或改变原门。扩展两个模型明确设置 eager 和 `sliding_window=null`；不把这次资格推广为 sliding-window 实现保证。

原 `rollout` 返回的 `policy.base_logits_dtype` 是原 float16 部署使用的静态字符串 `float16_then_float32`。本次额外 float32 对照保留这个原字段，但没有将其当作动态 dtype 观测；实际 case dtype 和真实 KV dtype 单独记录。未为使 metadata 看起来一致而改动生产函数。

## 时间、环境及剩余边界

环境为 Python 3.12.16、torch 2.14.1+cpu、NumPy 2.4.6、Transformers 4.51.3、tokenizers 0.21.4；单线程、deterministic algorithms，CUDA build 字段为 null。相关已安装框架源的八个文件与十个仓库依赖在执行前后均符合 [SOURCE_FREEZE.json](SOURCE_FREEZE.json)。

资格总 wall 38.3976 秒，包含导入、原 gate、两个扩展模型、校验与逐阶段日志；包装器 wall 42.1792 秒，最大 child RSS 365,187,072 字节。限制为 180 秒和 4 GiB address space。没有性能基线或提速结论，实际货币费用未知。

本次关闭的是真实库的小随机 Qwen3 与原生产函数之间的 CPU cache/attention/same-logits/梯度接口缺口。它不证明真实 tokenizer 与完整 Qwen 模型的组合、不证明公共 checkpoint 或 T4 CUDA、不恢复原云业务副作用，也不提供训练收益、encoder 充分性、多模态语义、收敛或全局 NDU 最优性结论。原云任务的只读状态核对另立记录，不并入这次 CPU 资格。

## 读取无损发布结果

[RESULT_PACKAGING.json](execution_v1/RESULT_PACKAGING.json) 同时保留原 JSON 与 gzip 的字节数和 SHA。原 JSON 私有副本在压缩前后均完成精确核验，公开重复副本只在解压核验通过后移出公开树；冻结 `run_once.py` 没有修改。这是发布打包，不是新实验。

```bash
python - <<'PY'
import gzip, hashlib, json
from pathlib import Path
p = Path("research/ndu_completion_20261219/qwen_cpu_interface_20261220/execution_v1/RESULT.json.gz")
raw = gzip.decompress(p.read_bytes())
assert len(raw) == 540055
assert hashlib.sha256(raw).hexdigest() == "99aeac781a563719b281986aea3e3155b282996c422100c3cfad76e16cc3f743"
result = json.loads(raw)
print(result["passed"])
PY
```
