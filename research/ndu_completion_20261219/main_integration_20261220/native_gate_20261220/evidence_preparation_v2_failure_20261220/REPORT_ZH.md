# 930 V2 准备：预检失败，未开始准备操作

唯一原生 job `1a293b24265-774e-c7c2` 实际 **exit 1**。完整 stderr 995 字节显示，V2 在旧 helper 的 `identity(binary)` 预检收到 `FileNotFoundError`。该调用位于 artifacts.mkdir、Git import/checkout 和全部 fmt/fix step 之前；没有准备 step 输出，没有启动 helper build 或测试。因此本次不能记为 930 已准备成功。

此前容量诊断的后置检查观察到 helper 存在且身份不变；本次较晚预检观察到原路径不可读取并报不存在。两个观察属于不同时间点，缺失原因未知，不据此宣称整片缓存或其他目录状态。没有新的 source-after manifest；“未开始准备操作”根据实际 traceback 与固定 V2 控制流得出，不是对未观测主机状态的推测。

V2 原字节为 22,285 字节/SHA `f67249184e6a52d900d0071477363f7b29171bb4a61a2ffc829c16bfd55934cc`，执行前发布提交为 `20b1ba8f79b0de4d5bc44ba14f4f50d44562e87d`。原 V2 保持；后续版本的运行与结果必须独立记录，本目录不包含 V3 结果，也不将 V2 重分类为成功。任何新源测试前仍须正常构建并资格验证 helper。

## 原件与读取边界

终态 failed、exit 1、output complete/durable，无自动重试、截断或外层 timeout。exit 498 字节、witness 207 字节、stderr 995 字节均完整取回并按原工具 size/SHA/EOF 校验。首次包含物理空 stdout 文件的批量读取失败；之后不包含该路径的三文件读取成功。

`STDOUT.logical.log.gz` 是 process_read 返回的完整 0 字节逻辑 stdout，终态 seen/stored 也均为 0。没有声称物理空 stdout 文件读取成功。完整私有 bundle 为 12,799 字节/SHA `3b189750e8c2635d3b2a0eb2af24d9ec499fc18b8b85fcf0fab7fd64d7f5aab9`，保留 request/start/terminal、失败读取与完整成功读取对象。

公开 traceback 全文仅作声明的私有 home、目标、地址、邮箱、nonce 替换，再无损 gzip，不删行或其余空白。公开 exit/witness/receipts 是派生表示；witness 内 exit SHA 仍绑定私有原件。此次失败没有因回收读取或准备新版本而重跑或改写。投影关系与全部发布文件身份见 `ARTIFACT_IDENTITIES.json`、`ARTIFACT_MANIFEST.json`。
