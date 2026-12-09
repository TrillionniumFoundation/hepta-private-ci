# 延迟预测研究：当前可验证结果与原件回收状态

**冻结 campaign 的总验收是 FAIL。** 原始小摘要及 stdout 已分别回读并校对；完整数组包在 provider 原始清单有真实最终 SHA 和大小，但目前没有取回可本地验证的数组正文。以下不会将缺失原件或未执行的后续门记作通过。没有重跑模型。

## 哪些结果可核实

- 全程只有一次 Colab CPU execute：`hepta-hmm-delayed-forecast-043f-20261208-colab-v1`，原云 job `95335856-e6ec-44f1-9e79-4447bd171531`。冻结原始 source 包 `dbf072843261192c69ab587afad6accd425d1e9388c7f72e58a8a7b87844bca9`，wrapper `ab094e23de83112d2e457a49f3055320d2232fc2323a0ba86f1e53b02fd90fe3`，PLAN `f6bb29bfd4464c6f7de21d671b349d99d37d1e0f71cf71f2e6aa54d7880406cb`。
- 原 summary 为 1,841 B，SHA `98fd316711eb75d366a4e51cf714274e2990f64ae005013636a033db882fc5fc`；原 stdout 为 1,743 B，SHA `31565316d7b815858d0e12f87214b00a9a91dbbae57be86fb5d8e85d7ce4333a`。这两份都在 `control/`。provider 确认原 stderr 为零字节。
- 两个重复都执行完成。在各重复内，冻结程序报告其梯度/状态/logits 等价性、时序、预测封存及其它要求通过；共 192 个真实 optimizer step。这是原程序的报告和停点所支持的结论，**不是**对每个原数组的独立复算。
- 进入总验收后，两个重复完成、第二 Python 进程载入六个最终 checkpoint、原主方法预算逐条比较发生在出错断言之前。可以从成功走到该行推知原主方法检查已通过，含 204 次 Model 构造；后续辅助方法次数、汇总状态/头行数及其它还未执行的断言不得据此写为已通过。
- 失败位置为 `experiment.py:318` 的 `assert not audit["source_exceptions"] and not recovered["audit"]["source_exceptions"]`。摘要未携带具体函数限定名、异常种类或计数；缺完整包时，这些值为未知。
- 科学子进程 wall 18.694074353 秒、用户 CPU 9.594625 秒、系统 CPU 0.908604 秒、max RSS 55,784 KiB；含打包 wrapper wall 19.882386797 秒。无新 FD sweep、模型或参数搜索、编码器或生产 EVAL。

## 哪些结果当前不能给出

不能给出三臂原始预测 NLL、相对 memoryless/Bayes 差异及其不确定性、stale 是否更好或更差、具体等价最大误差或精确源异常类型；不能把原始 `source_calls_total=null` 改写为 independently verified。不能证明外部 label custody、真实世界任务泛化、七类细胞必要或 RSI。

解析 Bayes 模型的任务本身有正的信息收益，来自冻结前独立枚举；其 NLL 0.5787123363 对只看末次观测模型 0.6210863746，差 0.0423740383 nats。这里的数字不来自三臂训练成绩。

## 原件回收链与误差归属

1. 原 runner 真正 stat、哈希了 `hmm-evidence.tar.gz`，size **1,522,816 B**，SHA `c930f2825896287ff34b561920dc518f16de48dc9361988dbc8e04a01318f155`。原 summary 另报告完整 `report.json` SHA `3cc0b46eef885c7be319fdac846c725c5c393afe04f2351a49dbb3737c3c43e4`。哈希承诺不能替代缺失正文。
2. 第一轮正式 collect 的本地主机 supervisor 在 90 秒超时（exit124）；只读 inspect 确认原 request 仍 REMOTE_TERMINAL、同一 job，无新远程执行。
3. 第二轮只读原件回收由正式 `hepta-compute collect` 返回 `COLAB_ADAPTER_OPERATION_FAILED`。随后只对原 account / provision-key / job / 已声明 artifact 调用了相同官方 account launcher 的原 `run fetch`，大包返回 `FileNotFoundError`；同 job 小 summary 返回 `retained_verified_artifact` 并逐 SHA 取回。
4. 只读原 job ledger 明确：大包从首次终态刷新起共六条 `artifact_cache_failed: OSError`；大包没有 verified cache，summary/stdout/stderr 三者均有且 SHA 正确。该时间线早于首次 collect 超时，不能把缓存缺失全部归因于该超时。
5. 同尺寸临时写入（无 provider、Model、RNG 或 optimizer）独立证实 Rog 的 `/tmp` 在 327,680 B 后返回 `EDQUOT`，而自有目录完整写入 1,522,816 B 成功。原 SDK 确实经 `tempfile.TemporaryDirectory` 下载文件，因此发现一个与首次缓存失败相容的可复现机制。原六条 OSError 没记 errno，故不把这个反例冒充历史 errno 的直接证明。
6. 原同 request 的官方 collect 单独使用自有 `TMPDIR` 后仍失败；同绑定的原大包 fetch 仍返回 `FileNotFoundError`。后续没有新增原 job 的 `artifact_cache_failed` 事件，大包仍无 verified cache。小包能从缓存读取，不证明当前远端大包仍可读取。没有改配置、重启、重训、绕过 account launcher、删除资源或将请求改标已收集。

`COLLECTION_DIAGNOSTIC.json`、`COLLECTION_AFTER_TMP_CHANGE.json` 与 `ORCHESTRATION.json` 保存控制原件。当前不能声称已 COLLECTED / release confirmed；若后续获得原始包，先校对原 SHA，然后运行纯数组离线复核，保留冻结 FAIL。

## 独立审计器反例

本地 CPython 3.12.16 的纯标准库诊断证实：成功处理 StopIteration 后返回 42 的函数，也会被原 `ever_exception => not_returned` 规则漏计。生成器两次 yield 后耗尽，旧逻辑会为单个 frame 计三次返回。详见 `trace-diagnostic/README.zh-CN.md` 及[官方 `sys.settrace` 语义](https://docs.python.org/3.13/library/sys.html#sys.settrace)。它证明通用日志定义有缺陷，并未确定 HMM 原异常条目为何。该诊断另计 0 Model、0 数据 RNG、0 optimizer；原门不改，原 FAIL 不洗绿。

## 针对下一次研究的改进

将每阶段摘要独立写入可回收的小型 artifact 并同步打印，含每臂 NLL/不确定性、精确异常限定名/类型/次数、各门 pass/fail/not_reached 以及原数组目录哈希；主方法和辅助方法预算在执行后、断言前保存，禁止因第一条门失败而把完整总表遗失。大型证据按有界块分割并在冻结时声明全部块；预检只用同尺寸临时字节验证原 collect 物理路径，另计 I/O，不运行模型。以上是后续设计，不任何方式重算或覆盖本次冻结结果。
