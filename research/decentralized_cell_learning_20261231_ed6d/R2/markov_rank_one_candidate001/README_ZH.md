# 有限 Markov 秩一编辑：只读源码归档 candidate001

此目录保存已冻结的纯数学正文、源级计划、固定驻留时间扩展、独立数学审阅，以及尚未由本归档代理求值或运行的 V8 控制源码/协议。目录存在不代表控制通过。状态以 STATUS.json 的归档范围为准，后续实际结果必须另存身份。

## 原件

- THEORY_ZH.md：有限正 Markov 平稳平均、分母、可达域与 z 二次目标。
- SOURCE_PLAN.json：原六组源级计划，保持原始字节。
- FIXED_HOLDING_TIME_EXTENSION_ZH.md：root 的固定驻留时间/单位时间收益及残差率界。
- RATE_EXTENSION_INDEPENDENT_REVIEW_ZH.md：本代理的独立数学审阅，新写入本次归档，不回填历史文件身份。
- fraction_controls_v8.js：自包含表达式返回 {run}，当前没有求值；候选公式与独立 Gauss-Jordan 参考分开。
- PROTOCOL.json：首次冻结前已明确加入固定驻留第七组；没有扩大到实际 R19 核、生产模型或采用。

## 身份与执行边界

SOURCE_MANIFEST.json 逐文件记录 UTF-8 大小、SHA256、计算出的 Git blob SHA，以及存在时的原始不可变 Git blob 身份。原件只按字节复制，未作为 JavaScript/Python 加载。STATUS.json 保留科学、工厂、语法与 native 执行均为零的归档快照。

V8 仅使用 BigInt 有理数及 Date.now 墙钟；不具有本次声明的 Linux CPU/地址空间保证。单次标志限于一个工厂实例，跨 isolate 的唯一运行身份仍由外层保存开始标志。主成功回执中的自动重试字段路径是 result.controls.automatic_retries。当前没有新科学通过、性能、真实用户效用或 BP 替代资格。

## 发布材料

INDEX.json 提供文件索引；GIT_PAYLOAD.json 是按本任务研究目录前缀组织的 UTF-8 发布材料，由 root 统一审阅和发布。本目录写入没有移动 Git ref。ARCHIVE_RECEIPT.json 记录归档与 payload 的实际字节身份；payload 不包含自身或回执，避免自引用。
