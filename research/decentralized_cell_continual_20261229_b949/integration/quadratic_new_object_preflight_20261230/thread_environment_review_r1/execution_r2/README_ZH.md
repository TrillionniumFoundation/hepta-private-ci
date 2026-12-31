# r2 独立环境与双线程观察：真实完成

本批仅闭合依赖与实际双线程环境，未读取 checkpoint/语料，0 次模型前向、0 次拟合。旧科学对象与 r1 准备失败原件保持不变。

## 实际结果

- 准备 job `1a2ca4d499e-13a23-f40`：exit 0、完整/持久终态已确认，10.275142736 秒。12 个 r1 wheel 只读复制后重新核完整 SHA，仅补取原锁最后 45,571 字节。全部 13 包版本/SHA 不变；隔离 pip config 为空，离线安装、pip check/inspect 均成功。
- 探针 job `1a2ca4e4777-13a23-f65`：exit 0、完整/持久终态已确认，5.590969548 秒。实际 CPUQuota 200%、MemoryMax 1 GiB、自身 affinity `[0,1]`；OpenBLAS 2、Torch 2/interop 1。Python 3.14.4、NumPy 2.4.6、Torch 2.14.1+cpu、threadpoolctl 3.6.0 均来自新独立 venv。
- 回执收集 job `1a2ca4f72c8-13a23-f83`：exit 0，21 原件/22 ZIP 成员全部取得并核验。

解释器为 `/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-isolated-cpu-env-20261230-r2/venv/bin/python`，实际 7,477,160 字节，SHA-256 `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`。

准备时 CPUQuota 100%、MemoryMax 1 GiB、nice 15；完成环境常规字节 850,057,682，根目录 1,079,072,637，余量 22,506,864,640。根目录限额是事后检查，不是内核磁盘配额。RLIMIT 是每进程继承约束，不宣称全树累计 CPU 上界。探针 CPU user/system 为 5.116374/0.247100 秒，peak RSS 339,677,184 字节。

## 原件与独立核验

`ENVIRONMENT_PREPARATION_RECEIPTS.zip` 为 939,538 字节，SHA-256 `f8c267267ed14ff246f977e18d32bd0d2feede393251a0b5a590397506e99f32`；含 21 原件及一份索引，原件总 3,629,621 字节。已双端核 CRC、精确名、逐件大小/SHA。

落盘 `PREPARATION_RESULT.json` 原件为 13,299 字节，SHA-256 `dced3b9e4e825211db0d006444bf2aad819faf9b7c6af17dbea00f325b9eafaf`，与完整 stdout 的 JSON 对象一致，不把两种序列化当成同一字节文件。完整 Runtime 请求/launch/status/read、解释器身份、探针原始两流与一次只读 SSH 传输拒绝均保留；后者只重读同 offset/version，未重启准备或探针。

探针完整 `-c` 源码 SHA 为 `e118e3c8bef310e49ca971f26e061497f226b29dce7924d712d80747d7c4cbab`，实际 request_digest 为 `97cee1ffe9659ddddc47bb33e7f7f77d549e767325abd0b1519795574c8b4b8b`。另行核对完整源码，不以 argv 打印的自报摘要单独证明身份。

## 仍需科学准入

原四种子材料与代码未改。实际 checkpoint/cache/dtype/shape/bytes、统计和基线验证屏障仍需在独立新对象内全部精确通过；任何差异原样拒绝，不降容差、不改缓存、不选部分种子。环境成功不能计作这些屏障、拟合或基础模型质量成功。新的 ROG 执行必须自称真实 Runtime 托管对象，不制造 Colab receipt；600/570 秒科学监督与资源合同另行末审。
