# Pythia-14m：独立 Colab 元数据与依赖预检

## 本步边界

本目录准备一个新的、正常 HeptaRuntime Colab 预检对象。当前只有源码、数据绑定与静态构建；尚未调用云端 plan/execute，也尚未在新 Colab 上导入模型类、实例化 tokenizer 或分词。

未来唯一入口只导入官方 GPTNeoX 类，读取已封存的三个公开 JSON 资产，实例化一个本地 fast tokenizer，并调用原 v2 `prepare_public_inputs.prepare` 一次。模型权重下载、模型实例化、完整模型 forward、候选构造、优化器更新和旧 qualification suite 均不在本步范围。原 fetch 仍为 UNKNOWN；本预检不重复该请求，不关闭它，也不把缺失的首次审批原文解释为永久拒绝。

原 prepare 会输出一个“prepared_not_executed”的后续科学协议，其中 112 个 forward 是未来上限，并不是本次预检实际执行的次数。这个文件的生成不授权执行科学 runner。

## 已恢复并核对的材料

1. 原 Source_Only ZIP 为 39,548 B，SHA256 `bde44a78e680edac06652c727c3e2056cc94fcaebf25ee7f7c4e4fc22fdfcaf7`。其旧 12 项合成控制记录保留；本轮未重跑，不将其冒认为 v2 或新 Colab 的资格。
2. 后续 v2 ZIP 为 22,800 B，SHA256 `1cf55e1c710af5dff712dd315a06e20bfd47ad6f38524b1773e5db9e88a9c424`。完整 transfer manifest、source manifest 和 6 个 Python 源均已逐字节核对。实际 roster 是五个主文件再加 `test_v2_binding.py`。
3. 当前远端 v2 的 6 个 Python 源和 RAW 文本已按精确文件路径作只读核验，7/7 与 ZIP 一致；没有扫描其他任务库存。此确认只说明已读文件当时的字节一致。
4. 三个资产均来自 `EleutherAI/pythia-14m` 固定 revision `f1545025bb394553a7f4e547db0874886f05ef9c` 的历史公开元数据。原 fetch receipt 的范围仅是元数据，不是模型权重。

| 资产 | 字节数 | SHA256 |
| --- | ---: | --- |
| config.json | 698 | f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17 |
| tokenizer.json | 2114042 | 870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2 |
| tokenizer_config.json | 4834 | eee017c5bd133137f45907bd0a6e781e2ccd1a533734b7ed2a2f2f4446659809 |

`PUBLIC_ASSETS.json` 的 SHA 是 `cdc53a4dba8a2b1ed7deaca4a02e471bc524d5e36e1b8c7f2e24028399c562e3`；v2 source manifest 的 SHA 是 `bb711a240f566be78cd19f60131685a208a5cd0b2b762124ae22916892da1542`；RAW 的 SHA 是 `bb89aa4c7ffe6ddda352852bcc315f797f92aec13036faf0d559fcca303c3f99`。

## 新环境怎样给出可复核事实

新 child 使用自身 `sys.executable`，通过 `-I -B` 启动，记录实际 Python、machine 及 NumPy/Torch/Transformers/tokenizers/safetensors distribution 版本。缺依赖或导入错误直接保留失败，不安装包、不改环境后静默重试。历史 Py3.14.4 / NumPy2.4.1 / Torch2.13cpu / Transformers5.20.2 只作为原已完成准备的历史记录，绝不写成新 Colab 的事实。

导入 `GPTNeoXForCausalLM`、`GPTNeoXConfig`、`GPTNeoXTokenizerFast` 后，核实际类的模块名、其源码属于当前 transformers 包目录，并记录 requested alias 到 resolved class 的映射及源码前后 SHA。v5 的 fast 名称可合法解析到 `GPTNeoXTokenizer`；不能仅因名称不同就伪判失败。这里的“官方类”指已安装 transformers 包公开 API 的身份，不是整套依赖的供应链认证。

仅检查 `forward`、`get_input_embeddings`、`get_output_embeddings`、`load_state_dict` 的存在及签名。`input_ids/attention_mask/position_ids/use_cache` 允许显式形参或 `**kwargs`，并如实标为“签名可能接收”。这不证明 checkpoint 加载成功、完整 forward 兼容、数值一致或未来科学协议可通过。

Torch intra-op 与 inter-op 各设为 1 并读取返回值核对；CPU affinity 为单核。HF offline、空 HF 缓存目录、CUDA 不可见、其他线程环境变量在 child 建立。没有 `from_pretrained`、pipeline、下载器、pip 或模型构造调用。

## 原 prepare 的一次直接复用

保留 6 个 v2 Python 文件原字节，只导入 `prepare_public_inputs` 与它依赖的 `greedy_io`；不导入或执行科学 runner、greedy core、两个 test 文件。prepare 自身仍核 source/asset/raw 的前后身份、官方类 alias 与源码身份、fast tokenizer 的实际类型及 EOS 规则。

四个原公开 prompt/target 与 32 个保护前缀固定，不据结果改文本。原方法 prompt 与 target 分别编码、不加 special tokens，target 末尾加 EOS，保持原 leading spaces，核 target 与拼接文本的 roundtrip。

这一路径源级直接调用数为 tokenizer 构造 1、encode 40、decode 8。新 runner 的 profile 按“调用方模块为 prepare_public_inputs”记录对应 Python 函数入口；如果安装版本没有可跟踪的 Python 入口，或实际计数不一致，预检失败并保留计数，不用旧记录补齐。它不统计 tokenizer Rust 内部步骤为另一次外部 encode。

新 `INPUTS.json` 必须逐字节等于原历史文件：12,060 B，SHA `54ae17f938ad30bb7dbaf630d680457485346c86eb2d874d7efad2b7c10ea065`。历史结果为 12 个目标 token 位置、四个长度均 3（含 EOS）、编辑 token IDs `[0,2502,4797]`；这些在本次准备阶段仍只是历史事实。新 `SOFTWARE_LOCK.json` 和由它绑定的新 `PROTOCOL.json` 则必须记录新环境，不要求等于旧软件锁。

## 约束、计数及失败保全

除了无下载/模型调用的源码范围，runner 安装 Python audit hook 和主线程 profile：拒绝网络连接/DNS、子进程、常见 checkpoint 文件打开、pretrained 下载/加载入口和 GPTNeoX model 构造/forward 入口。命中计数即使被第三方库捕获也不能判为成功。它是额外的可观察限制，不宣称验证整个 NumPy/PyTorch/tokenizers 原生库实现，更不宣称 OS 隔离安全证明。

官方 import 和 prepare 都有 attempted/completed。每阶段 JSONL 刷盘，最终结果记录读取次数、已读字节、源码前后身份及计数。中途 hard kill 时，缺失的最终计数保持缺失；已有事件只证明相应阶段曾开始。外层不把 child 已回收自动解释为 tokenizer 或科学结果成功。

外层复用已合格、原字节未改的 `wire_process_cleanup_v2.py`，SHA `68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2`。这是已有 helper 的复用，不重新声称完成其 qualification。父进程用 `wait4` 取得终态和 CPU/RSS，finally 有界 kill/reap；若终态未知，CPU/RSS 保持 null。逐个 artifact 读取均有 byte cap 和异常记录；最终文件写失败仍向 stdout 输出完整外层 receipt。

新资源上界为 1 CPU；child CPU soft 90 s / hard 91 s，wall 120 s，cleanup 5 s；地址空间最多 8 GiB，单文件最多 8 MiB。更严的继承 limits 保留。地址空间上界不是实际 RSS，也不等同 HeptaRuntime profile 名称中的 working-data 配额。实际峰值 RSS 用 wait4 记录。payload archive 最多 3 MiB、解压最多 4 MiB、40 成员；输出收取总预算 8 MiB，失败探测字节计入。

## 冻结与云执行接口

`build_preflight.py` 只读取/哈希、AST 解析与封装；不 import 新 runner、旧 prepare 或第三方 ML 包。生成 `SOURCE_PAYLOAD_V1.zip`、`GREEDY_COLAB_PREFLIGHT_V1.py`、`SOURCE_FREEZE.json`、`BUNDLE_MANIFEST_V1.json` 与静态检查记录。SOURCE_FREEZE 覆盖新入口、原 source/metadata、协议、说明与历史对照文件；外层脚本嵌入 archive/freeze/protocol 三个 SHA。

root 全文审阅后，才可通过正常 HeptaRuntime Colab plan/execute 提交这个新 request。具体 profile 与 task routing 以真实 plan 回执为准，prepared 协议中的 provider 不能替代云执行证据。子代理不提交该任务。

未来收取 `result/COLLECTED_PUBLIC.json`、prepared 三个 JSON、`PREFLIGHT_REPORT.json` 与状态文件；私有 stderr 和 BUNDLE_EXECUTION 留私有归档。公开投影不会包含旧远端 host/path、账户、模型数组或私有回执原文。即使预检成功，也只关闭新 Colab 的 metadata/tokenizer/API 身份前置条件；旧 fetch UNKNOWN 与真实权重编辑实验仍是独立事项。
