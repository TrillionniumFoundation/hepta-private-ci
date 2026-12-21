# Ordered F64 margin：唯一保存分析的执行候选

目前 SOURCE ONLY；没有执行本入口或科学 analyze.py。科学九件不改，固定发布 e393da4598cbc1cdf13df2fd2c1e495b4fb492ab，科学 freeze b594ea9f25c2369b6ac4b2e2df4c03266dbd5b3766f9b4e0fa1a002bf2a620e1。根代理实际 publication receipt 已逐字复制为本目录 SCIENTIFIC_PUBLICATION_RECEIPT.json；其来源 SHA 为 cb78c20a3203276b055d59bac92d226a68153d962fa2ac3cc3ba14f5f50fc38a。

## 启动前与路径

PLAN.json 固定 canonical 九源路径、完整旧 raw/四份原 H receipt、primary CPython3.12.16、原 Owner a242、67 个科学 stdlib（由已冻结 RUNTIME_BINDINGS 读取）和 Owner 额外四文件。外层自己的四源由 CANDIDATE_MANIFEST 整体绑定，caller 传入实际 manifest SHA；入口先核精确目录和自身全部字节再读 plan。父进程不 import 任一科学 helper，仅在字节门后加载原 Owner。父/子均 -I -S -B、optimize=0，同一新空且从未存在的 -X pycache_prefix。

新 owned 根固定 /tmp/hepta-ndu-ordered-margin-282018167c22-v1，与全部源/原件互不包含；必须不存在，actual parent filesystem 至少 16MiB，普通 create-only mkdir，不用 H 原子文件写入产生 sidecar。cache_v1 只作为不存在路径传入，父子均不创建它；source 首末检查其不存在。子输出仅为 owned 根下 analysis。旧 runtime 控制文件、旧 raw、旧 receipts 不写。

仅传递固定 `analyze.py --raw ... --execution ... --output ... --cache-prefix ... --freeze-sha256 ... --publication ... --publication-receipt ... --publication-receipt-sha256 ...`。精确完整 argv 见外部 REQUEST.json；不能换 publication、复用旧输出、修阈值后原名重跑。上游实际请求需直接用 timeout 300s 调本入口并保存真实 exec/write_stdin 回包，不能把内部 intended_exit 当真正工具终态。

## 身份与数值范围

父进程在 child 创建前/收尾后分别核九源、两层来源共 48 raw+4旧工具文件、67 stdlib、固定解释器、Owner及四额外导入文件、真实 Git 内容/blob/ls-remote receipt。同一源路径的字节身份检查不是并发写锁；67+4 声明身份不是整个 OS/共享库闭包。不清空 LD_PRELOAD/LD_LIBRARY_PATH/LD_AUDIT 以制造通过，存在任何未声明值即拒绝启动。

科学范围严格保持60个已有legacy logits输入、原532次调用/1064保存行的校验、Fraction affine误差与margin分析；没有新actor/native/model/RNG/optimizer调用。本外层通过 ctypes 使用原 Owner 的 Linux 进程所有权系统调用，不把这些进程监督调用算成 HIA 或模型执行。旧文件只核字节，数值解释仅由唯一 child 完成。

## 真正生命周期与异常

原 Owner 不改：初始同PID namespace/default SIGCHLD/单线程/ECHILD、subreaper；自己的新session子进程；waitid WNOWAIT观察；在尚未reap时确认owned group然后一次收尾；实际Popen.wait；最终drain到ECHILD。child内部原120s deadline，Owner wait150s、原reap5s/drain5s，上游timeout300s（TERM后5s KILL）；不是所有阻塞I/O的无条件总耗时保证。上游超时、取消或未知时保留原作业，不能声称children已空或换key重启。

日志回调先入内存；write/flush/fsync异常永久锁存且不阻断finally清理。准备/启动后检查锁存；任何后续错误仍清理同一child。stdout/stderr及最后journal关闭错误都进入失败。成功须同时满足真正kernel CLD_EXITED/status0、实际wait0、未timeout、最终ECHILD/observed=[]、源首末一致和完整child manifest。提前bootstrap、空间或mkdir失败可能只有外部stderr/真实exit，不伪造成功RESULT。

## 结束产物与不扩展结论

保存 START、完整stdout/stderr、ownership事件、CHILD_WAIT、RESULT、排除自身的MANIFEST和全部原child输出；只解析60行JSONL/CSV及summary，不复算margin或原atoms。child的普通inconclusive、tie和与旧softmax不同均保留，不要求strict通过数量。科学成果仍仅60保存点，不升级为全history、全费用、模型质量或速度资格。

根审此四源/manifest与精确候选request，预发布/实际回读执行字节后，须另发唯一执行授权。源码准备及AST通过本身不是已运行。
