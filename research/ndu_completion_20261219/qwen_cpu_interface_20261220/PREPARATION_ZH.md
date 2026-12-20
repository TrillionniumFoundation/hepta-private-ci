# 真实小随机 Qwen3 CPU 接口资格：执行前冻结

## 为什么这一门可做

原 `neural_adapter_v4/tensor_checks.py` 的 `verify()` 没有强制 CUDA 分支，内部已经构造真实 `Qwen3ForCausalLM` 的小随机配置，调用原 `rollout`、`committed_path_logq` 并反向传播。因此新资格先原封不动执行该函数，不跳过其任何门，也不重写其中的 Qwen 检查。CPU 执行结果只属于新的本地资格，不能替代原云请求在其 CUDA 环境里的执行证据。

前一份 CPU autograd 资格用了合成 frozen-feature generator，已检查生产 head/score/surrogate 的梯度。现在补的缺口是实际 pinned Transformers Qwen3 的缓存和前向接口。源码准备期间只阅读源、核 SHA 和解析 Python AST；没有实例化或运行新模型。新源与协议需先发布，随后才执行一次。

## 独立对照

额外创建两个同 seed 的小随机 Qwen3：词表 12、hidden 16、两层、两个 query heads、一个 KV head、head dimension 8；分别使用 CPU float32 和 float16，attention 明确固定为 eager。原 rank-4 head 仍由 `policy.install_head` 创建，A 沿用原随机初始化，先检查零 B 保持 base，然后设置事先声明的非零 B 数值 fixture。扩展 Qwen 部分没有优化器更新；原 `verify()` 保留自身的合成 Adam 资格。所有模型都不下载公共权重。

生产侧调用原 `canonical_features`、`frozen_feature`、`teacher_path_logq`、`rollout` 与 `committed_path_logq`。独立侧调用真实 `Qwen3ForCausalLM.forward` 的完整前缀、`use_cache=False`、完整输出头，再对合法 FSA 集合选择 logits 并归一化完整路径。独立侧不调用生产 cached-feature API 或 `legal_logits`。两侧比较 hidden、base/logits、完整路径分数和 A/B 梯度。

另直接观察真实 `DynamicCache` 的类型、每层长度、KV 形状和 dtype；增量追加须保留已缓存的前缀，且与一次完整前缀创建的真实 cache 数值相符。输入含多字节 token，token 长度与输出字节长度分别计数。固定路径覆盖两种 EOS 以及相同文本的不同分词路径。

真实 eager attention tensor 还提供显式对照：未来 key 权重为零；固定 key mask 的零位置权重为零；同位置在全一 mask 的最后 query 中严格为正；行归一化；增加未来 token 不改变已有 prefix hidden。这只覆盖固定无 padding 单序列及明确的 key-mask 对照，不能称批处理或 padding 资格。

四个固定采样 seed 每种 dtype 各调用四次原 sampler，随后比较同 cached-prefix 重放和独立完整前缀。原 same-logits `1e-12` 门保持不变。float32/float16 对照容差在 `PROTOCOL.json` 中固定；float16 另限制完整梯度相对 L2 误差，避免只用绝对容差掩盖小梯度差异。

## 复用与保留的范围

原四个生产模块沿用已发布 `PRODUCTION_MODULES.json`；通过原 CPU qualifier 的已有 loader 装载。原 loader、比较器、梯度提取器与明确命名的 `FixtureBinding` 一并保留 SHA。真实 tokenizer/model 组合仍未由这个词表 12 的 fixture 验证。

未调用 `from_pretrained`、云 runtime、原训练 main、`generate` 或网络，不替换任何模型方法，不 monkey patch。只复用已安装的 torch 2.14.1+cpu、Transformers 4.51.3、NumPy 2.4.6、tokenizers 0.21.4。全部代码、协议、生产依赖与相关已安装 Qwen3/cache/attention 源身份写入 `SOURCE_FREEZE.json`。

执行限制为一次、180 秒、4 GiB address space。原始 stdout/stderr、逐阶段 journal、部分结果与所有失败均保存；失败不能通过改容差、换 seed 或覆盖结果来隐藏。结果不能推出全尺寸公共 Qwen checkpoint、原 CUDA 后端、已训练模型效果、encoder 充分性、多模态联合转移模型、收敛或全局 NDU 最优性。
