# 原始研究包的恢复与复核

本目录的 UTF8 envelope 保留原 bundle 全文字节及其 bytes/SHA256。
bundle 内又逐成员保留原字及 bytes/SHA256。表格和单独 JSON 视图便于阅读；格式化视图的字节不等于原冻结文件。
例如 three_arm_guarded240_v2/SOURCE_FREEZE.json 是紧凑视图；实际 H argv 使用的完整原 SOURCE_FREEZE.json 位于 SOURCE_V2_ORIGINAL_UTF8.json 的 source_v1 成员中。

可以在本机用 Python 3 将一个 envelope 恢复到**新的**目录：
~~~sh
python3 tools/extract_utf8_envelope.py path/to/SOURCE_V2_ORIGINAL_UTF8.json /absolute/new-review-directory
~~~
该工具验证两层完整字节 pin 后恢复成员，不调用任何模型、编译器、H、云或归档内入口。
路径及完整解码大小先验证；既有目录拒绝覆盖。新输出供审阅，原 request 中的主机、namespace、依赖和预算保持原记录。

新执行需要重新建立明确的请求和完整依赖身份；不要删掉旧 run_v1 后重用原 key。
仅提取归档不等于生产运行或注册能力。

ROOT_HELPERS.js 是原独立检查器实际使用的无损JSON/UTF8/字节/pin辅助代码。
源码按函数体形式封存，可在 JavaScript 中用 Function(helperSource)() 取得 h。
各 ROOT_VERIFY.js 同样返回具名复核函数；它们只消费已有 source/actual/parent 字节。
例如 DAG 的 reviewDag(h, sourceBundle, actualBundle, previousQ48Source)；
whitening 的 reviewWhitening(h, originalBundle, successorBundle, actualBundle, originalRustSource)。
参数所需原字和来源 pin 均在相应 bundle 的依赖及 provenance 成员中。

H 的64-bit request_fingerprint不能用普通JSON.parse后作为准确整数；
ROOT_HELPERS.losslessJSON将超安全整数保存为十进制字符串。原工具响应文本同时完整保留。
这些字节工具用于功能互操作与证据校验。
