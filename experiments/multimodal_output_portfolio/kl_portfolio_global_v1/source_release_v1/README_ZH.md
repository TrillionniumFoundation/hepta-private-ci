# 可执行的 KL portfolio 独立资格

唯一科学入口 `source/kl_portfolio_once.py`：Python≥3.10、Linux标准库，单源不依赖本目录的其他文件。它实现严格有理exp/log、1–5动作全区间求解、固定8组案例和一次有界父子进程执行。当前仅源码与AST/compile检查，**未执行候选/矩阵**。

## 正常启动

正式公开数学profile：`public-ml-600s-work1g-art32m-v1`，Colab/qiqian/CPU，timeout600，唯一request id见REQUEST_TEMPLATE。上传冻结单源后直接执行文件即可，不需要argv：默认新建`first_qualification_v1`，产`KL_PORTFOLIO_ACTUAL_V1.zip`。正式plan必须独立绑定source完整SHA；程序的自读SHA是实际来源证据，不能代替外部plan的授权。直接正常进程也可显式传`--expected-source-sha SHA --output first_qualification_v1 --artifact KL_PORTFOLIO_ACTUAL_V1.zip`。

不得已有同名output/ZIP/最终receipt，不覆盖、不自动重试。root唯一实际启动。没有下载、安装、模型、目标、私有输入、H/native/Git或credential读取。账户/会话可用性由正式控制面准入，不由此文件管理。

## 预算与保存

1 CPU affinity，子AS512MiB、CPU430/450、科学wall480秒，父AS512MiB、CPU60/75。父在fork前暂保留hard450以让子430/450合法，Popen返回/抛错后只把父降到60/75。总CPU硬上限525秒，不称两者共用450。两个进程AS之和上界1GiB，实际RSS另报。

父等子最多500秒；wrapper570秒触发失败，600秒绝对结束。原始journal≤16MiB，controls≤8MiB，全部原件≤25MiB，ZIP≤28MiB，ZIP+最终receipt≤32MiB，至少96MiB可用盘。日志各1MiB验收门，超界终止且不声称完整成功。所有cap是失败边界，不保证首次能在边界内完成；不因超限缩小问题、降低精度或提高预算。

每个请求、完整typed返回、异常均在调用方断言前追加JSONL，flush/fsync/full-byte readback后才ACK。journal文件和新目录项在首ACK前同步。每条仍有full-content SHA、offset和sequence；返回了但保全失败分开计数。预期点限额失败在首个完整point之后发生，必须保留该point及覆盖前缀。后端失败同样保留此前返回。

终态完整读取journal，解码全部Fraction/Interval/tuple/list/maps后逐字roundtrip，核原源前后、完整两流、streaming ZIP全member SHA/CRC/EOF。最终receipt在ZIP外避免自哈希循环，同时**全文输出normal stdout**；消费时同时要求实际normal exit0/full streams、最终receipt passed和ZIP全SHA，不能只信ZIP内尚未完成归档的OUTER_STATUS。

## 意义及限制

5个正常优化问题，包含一个非恒定5动作；其余3动作，2个案例各15个独立primal网格点，固定54顶层请求/47返回/7预期异常。后台和检查条数运行后实计。五动作支持使未来4模态+Stop菜单在shape上可接；当前public Q不是B2真实action Q，不声称物理接线完成。

与heuristic softmax和各确定性顶点比较时保留各自真实KL项。全局证书来自完整一维覆盖和显式有理p的primal下界，不来自网格或局部驻点。eta0/tau0不属于此接口。详见THEORY与CASE_MATRIX。未来实际统计、归档和完整错误须以唯一返回为准。
