# 共享完整图资格的专用执行外层：源码候选

本目录仅提供三个待审文件，不是执行授权。冻结、Git 预发布及逐字回读完成后，仍需主代理单独授权一次资格。没有训练入口、评估模式或自动重试；不得借旧 export/score 的 mode 放行新科学任务。

## 固定身份及入口

唯一科学入口是相邻 `factorized_exact_training_20261221/qualify_shared.py`，七科学源逐项验证。外层只接受本目录 `collect.py`。科学 freeze 的 schema 是 `hepta.factorized-exact-qualification.freeze.v1`；三个外层文件的 freeze 使用 `hepta.factorized-exact-qualification-execution.freeze.v1`，必须含 `files`、`scientific_freeze`（完整大小和 SHA256）及 `support_freeze`。因此外层 freeze 直接绑定那一份七源科学 freeze，不能换另一资格源码。

`--execution-support` 必须指向既有固定执行支持目录：freeze 为 621 B、SHA256 `b599ffb7c092e43c88c9754383f4e088bc791984f4d0ca96e6deeb074766f621`。其四个成员逐字节核验。只导入其中原样的 `ownership.py`（a242cbb4…）与 `io_common.py` 的纯文件函数；不调用旧 evaluation collector，不使用其 mode、snapshot 或 business arguments，也不修改冻结文件。

先核所有本目录、七科学源和支持源字节，再按完整文件路径导入 Owner、纯文件函数及 `shared_identity.py`。后者仅含标准库身份门，复用其原 `capture` 核对固定 15 helper、原 model、七输入和科学 PLAN。这里不导入 Torch、模型、生成器或资格计算。每次 snapshot 重核这些字节和已载模块的真实路径。

运行时固定 ROG 隔离 Python 3.14.4，解析后二进制 SHA256 `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`；禁止 `-O`。科学驱动自己再核 NumPy/Torch、2/1 线程及完整导入来源。源和输入前后相等，所有新输出与源、支持、原模型、输入、运行时双向隔离；新目录 exclusive 创建。预检失败时不会创建 owned child，原工具失败回包必须保留，不能声称存在完整科学结果目录。

## 真实退出与失败收尾

collector 生命周期来自已审 V2：使用同一未改 Owner、`WNOWAIT` 保留 leader 身份、仅管理自己创建的组、真实 `Popen.wait` 和最终 ECHILD。科学等待 900 秒，leader reap 与 adopted drain 各有 5 秒窗口；正式上游 wholejob 固定 1050 秒、4 GiB、CPU 200%、nice 10。这些不构成包含全部预检、文件 I/O、fsync 或远端服务的绝对总上限。

事件写入、flush 或 fsync 的普通异常只锁存到内存，不能打断已经 owned 的清理；最终 emit 和 journal.close 也必须成功才发布成功 receipt。日志完整性与 ECHILD 清空分别记录。若实际等待/清理/字节核对/科学断言失败，整体失败，不放宽条件重跑。

不宣称可终止任意脱组 live descendant；未确认最终 ECHILD、出现 adopted 记录或 cleanup incomplete 都不能通过。正常流程最终 ECHILD 后仅做已载标准库函数的文件读取/哈希/fsync，无新子进程或科学导入。继承原 Owner 的操作系统假设和边界，不推断 namespace、PID 或 SIGCHLD 条件。

## 成功接线及保留范围

driver 实际退出必须为 0，未超时，输出完整，前后 snapshot 和七源驱动身份相同；内部 RESULT 必须 passed/exit0、三种子全部 attempted/completed/restored，PLAN 相同、零 optimizer 更新及零生成类别抽样，没有 validation/test。必须记录 324 梯度张量比较、216 差分比较、216 扰动 forward、9 anchor forward 和 72,386,880 返回 forward MAC。每 seed 的三图 108 比较先完成，再做该 seed 的 72 扰动；不是跨 seed 先完成全部 backward。

完整科学 MANIFEST 按所有成员重新计算，并与 seed artifacts、导入路径及 declared counts 一起检查。内部 `passed` 不能代替实际退出；`DRIVER_WAIT.json` 绑定真正的 owned `Popen.wait` 返回、argv 和驱动字节。`EXIT_RECEIPT.json` 的 schema 为 `hepta.factorized-exact-qualification.exit.v1`，只在实际等待、完整原件及最后日志关闭均成功后生成，绑定 qualification manifest/result 和两套 freeze。

receipt 只证明其拥有的科学 driver；collector 自身的操作系统退出必须由上游正式工具另行观察和保存。必须保留原 stdout/stderr、事件、RESULT、完整 manifest、真实上游终态和所有失败。当前候选只有 AST/静态审阅；不运行科学门、不提前训练，不将 MAC 恒等改写为速度结论。
