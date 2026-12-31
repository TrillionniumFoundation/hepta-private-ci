# Trainable critic 32+10 唯一普通 Colab 运输

本包只运输已经 ROOT 独立全文接受的固定资格。原 45 个科学 payload、4 个原元数据共 49 文件逐字保留；冻结 SHA 为 `e223c2aafdb38e30a75eff0ba113ad7402476c697ce8f1feff2d0a5de3d600ee`。SOURCE_ONLY/pending 原字段不改。新运输不调整输入、分支、阈值、工作上限或参考方法。

## 已有执行授权和环境

ROOT 已明确授权：完成本轮具体 source/resource/argv/time/first-error preflight 后，唯一执行这个新 42-call 资格，不另等例行批准。该授权依据在 `AUTHORIZATION_BASIS_V1.json`，不是伪造 ROOT 签发的新审阅文件。

正常 HeptaRuntime Colab public profile `public-ml-600s-work1g-art32m-v1`，request `ndu-trainable42-ca8ebade3ce1-v1`。独立环境探测已经一次正式 plan/execute/collect，收取并释放自有资源；0 科学。默认解释器为 3.13.18，但系统预装 `/usr/bin/python3.12` 实际为 3.12.3，8,014,048 字节，SHA `665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a`。不安装、更换或修改任何 provider 环境。

public source 在默认解释器中仅有界还原精确源，重核该 Python 二进制，之后 `execve` 到原 3.12 解释器。每次真实启动再次核 SHA；观察结果不代替实际 gate。科学 CLI 精确使用 `--source-freeze-sha256`，并以原 `RUN_QUALIFICATION.py` 进入。无网络调用或外部数据输入。

## 有界生命周期

一次 request 的正规 plan 准入后至多一次 execute，随后同 request collect 与正常 own release。UNKNOWN 只观察原 ID，不换 key，不自动科学重试，不接管或释放其他 lease。旧 metric UNKNOWN 以及旧未完成任务完全独立。

科学保持 Python 3.12、CPU 0 单 affinity、AS soft/hard 512 MiB、FSIZE soft/hard 2 MiB。父运输进程的 FSIZE 为 32 MiB，仅为写声明 ZIP；独立 child 在 exec 原科学入口前硬降到 2 MiB并写 CHILD_GATE。AS 不是聚合 cgroup 内存证明，任何层均不主张 aggregate 2 GiB。

原 phase 240 秒、每调用 5 秒不变。材料还原正常门 10 秒；整个 parent 启动到科学前正常门 15 秒。监督器 deadline 260 秒，原 cleanup 尝试最多 5 秒，实际完整科学树必须不超过 270 秒；整个 driver 285 秒持续 SIGALRM/monotonic 门含材料还原、预检、科学、清理、读回和归档；provider 总任务 300 秒。时间余量不是成功保证，任一超时保留失败并停止后续科学调用。

复用已独审 `completion_supervisor.py`，SHA `acb21fda4d9f7b9c8bc6ab4ef8d1224dc808c6b61f2ebb364002a450e9841048`。其 imported `supervise` 保留第一异常/traceback，parent/child close 与清理错误只作 secondary；清理仍需尝试。没有有效 leader PID 时 process_created 是 null，不假造 false。必须 waitpid ECHILD 后才读取输出大小、hash和归档。

## 结果集合和独立性

从原 `q_contract.py` 的 POSITIVE_IDS、NEGATIVE_SPECS、TOP_FILES 字面量和固定 writer 组合生成 134 个正常路径，并与原 budget 的 10 正、22 拒精确核对；FAILURE.json 是唯一额外科学路径，最多 135 件。32 候选全部产生 97 原件、加 CASE_SEAL 后 98 件逐字封存，之后才 import 独立 degree-5 reference；10 参考固定 10,970 arithmetic steps。这里不导入、重跑或数值重算候选或参考。

运输在 ECHILD 后只核原 JSON 的 schema、134 路径、32+10/10+22、十个 gate、97/31 两个原封存成员表、源码前后、资源、时序和逻辑工作记录。完整数学意义仍由 ROOT 后续独立原件审阅接受。

正常 actual 集合 139 文件：134 science、2 science logs、CHILD_GATE、RUN_RECEIPT、ARTIFACT_MANIFEST。失败路径原件完整保留，transport actual 上限 160。两 ZIP 中保持全部 source、原元数据、运输源码、prerequisites、RUN、PACKET、public source 与 actual 原始字节；未使用卷是合法空 ZIP，不伪造科学产物。

`passed_before_final_exit` 均是临时门。最终 stdout flush、持久 clock/disarm 或最终退出失败，均以权威非零 exit 为准；若最后归档后才发生异常，原 traceback 留在平台 stderr，已写入 provisional pass 不被改写。不能仅凭 Q.pass 或 H 包装进程成功推断科学闭合。收取必须逐成员 CRC/SHA、全部原件和平台两流字节核验。

## 费用与范围

候选 Work、参考 arithmetic steps、比较与序列化、host wall/CPU、provider生命周期分别记录。32+10 不构成自然 encoder/critic 训练，也不识别真实条件律、物理成本或全局策略收益。R22 仍只覆盖 pre-expired deadline。所有原 NULL 和未覆盖边界保持。

## 无损包装 V2

V1 metadata builder 因 public source 281,921 B 超 262,144 B 拒绝，0 plan/0 科学，原件和 exit1 保留。V2 仅将原有 UTF-8 源的 packet成员从 base64 字段改为 text 字段；解包重新编码 UTF-8 后逐字核原 bytes/SHA，所有原科学文件不变。外层仍 zlib+base64 并受同一 source/packet/静态容量门。V2 当前实际大小由 BUILD_RECEIPT 提供，不能从压缩预期宣称通过。
