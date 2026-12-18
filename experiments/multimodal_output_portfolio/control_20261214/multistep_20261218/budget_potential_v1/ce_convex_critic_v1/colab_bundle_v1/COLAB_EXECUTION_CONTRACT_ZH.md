# Colab 唯一执行包与回收合同

## 科学身份

科学冻结提交为 f24f5f5be086312d4b77fcf35850957786c86838。
协议 SHA256 为 73a547868ab00cb90ae4309c3fedfe05248fc506e9369dc6c90c7dedac6c4881。
从该提交逐字读回 19 件文件，含 18 件最终源/协议/格式化记录及 root 独立审阅。
Git blob、字节数、SHA256 与冻结身份全部核对，并核对 source ZIP 的 CRC 和解压原字节。

COLAB_TEMPLATE.py 是可读审阅模板，含两个待替换的 payload 字符串，不作为执行入口。
COLAB_BUNDLE.py 是真正单文件入口。它只将已核对 ZIP/manifest 填入那两个常量，
AST 归一化比较确认其余代码完全相同。
FROZEN_SOURCES.zip 是原始源包；解包后的科学文件逐字不变。
本目录的准备、归档、AST 和格式化工作没有执行任何 loss、fit、oracle 或模型调用。

## 一次身份与正常工具链

唯一 router request-id：ndu81f0-convex-colab-f24f5f5b-v1。
正常 ROG 源路径：
/home/qian-qi/HeptaRuntimeTasks/ndu-convex-f24f5f5b-81f0-v1/COLAB_BUNDLE.py。
REQUESTS.json 保留 create source、whole-file SHA 回读、plan、execute、inspect、collect 的完整 H 参数。

在 root 审阅并冻结本包后，先 create-only 暂存并核 whole-file SHA，再执行此新身份的一次普通 plan。
plan 决定当前账户/资源可用性；原 qualification cleanup 的失败不等于新请求必然无容量。
也不把旧 runtime 当成已释放，不向新请求注入或改写旧 provision key。
正常 plan 若报告 busy/blocked/error，原样保存，不改账户、锁、额度或既有身份。
只有 PLANNED 的 source/request 绑定审阅通过后，才能按同一身份 execute 一次。
没有新增资格探测、包安装、自动科学重跑或账户轮换。

## 三层时间与资源

冻结科学 RUN_ONCE 仍是 90 秒 wall、60 秒 CPU、512 MiB 地址空间、BLAS=1。
它独立设置并回读子进程限制，输出各 profile 的原始 trace、case 和资源终态。
本包的 supervisor 最多等 105 秒，只用于允许该冻结执行器完成自身超时处理。
provider timeout 预定为 120 秒，额外时间只供源解包和完整原件归档；
不会把科学 wall 从 90 秒改为 120 秒。
ROG execute 管理进程的 660 秒等待预算是路由/收集预算，不是科学计算预算。
实际 wall、CPU、版本、二进制/BLAS 身份分别保留，不能混报。

NumPy 兼容合同仍为事前固定的 2.x release / float64 / lstsq / solve。
实际 NumPy、mpmath、Python 与已加载 NumPy/BLAS 二进制 SHA 在任何 fit 前保存；
不兼容时停止并保留原件，不安装包或改范围。
Python 仍要求 3.13.18，mpmath 仍要求 1.3.0。

## 完整产物与失败

云端 create-only 根为当前工作目录下 convex_f24f5f5b_v1。
嵌入的原 RUN_ONCE 在 science 子目录内创建自己的 execution_v1 与 results_v1。
外层只监督自己启动的新进程组；不会向既有 runtime 或任意 PID 发信号。
读取部分或损坏的 END JSON 时保留读取错误，仍归档全部实际原件。

DELIVERY.zip 包含全部原始科学源、实际 bundle 原件、wrapper stdout/stderr、
CLAIM、source binding、执行与结果目录，以及完整或部分 CASES/TRACE/失败。
每个成员的原字节、SHA、大小有独立 manifest；ZIP 使用固定时间戳并逐件解压回读比较。
DELIVERY.json 与 ZIP 分开，避免自引用 SHA。
最多 128 个原文件、16 MiB 未压缩原件；超出会报告归档合同失败，
保留云端原文件，绝不截断 case 或丢弃不利结果。
正常 collect 的总运输上限为 32 MiB。

只直接请求五个 JSON/ZIP 产物；所有 .py 原件都在 ZIP 内。
这是为保留原字节，不是放弃 collector 的 hash 检查：
任何内容 mismatch 仍是失败，必须保留原响应并通过正常工具对账。

拿到归档后先独立核完整 ZIP SHA、每个 CRC、逐成员 bytes/SHA 和 source/protocol 身份，
再解读结果。科学成功还必须有原 RUN_ONCE 的 complete、真实 329/599/675 与四个预定 profile。
artifact 收集成功与科学成功分开；任何失败都不能自动触发第二次 fit。
