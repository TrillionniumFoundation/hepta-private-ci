# shared-z 正常 GitHub CI 与双流发布器独立静态审阅

## 结论与范围

本次声明范围内未见静态阻断。审阅包为 8a373b1c34a970c1414007f1347d58f605fda018；最终 workflow 73a11f5068362e974639d43b16f2ada082e3fe77、RUN 75ad04fb7aab424a5d38419fe36392200ad92e79、publisher 0f32ae530a445cb6eeb96fb15da87df8f864c7a7。ROOT 负责正常发布和一次执行；本审阅没有调用 H、执行候选、import、AST、模型、CI 派发或修改 ref。

完整读最终 workflow 249 行、publisher 296 行、RUN、合同和预算；此前已读原 workflow 249 行及 publisher 264 行。科学源码 20f6af48c18023a217e21295a8c2afdf7fb49d98、INPUT b64842a68329ca3e812ad7af015af834c085955c、PROCESS 4a94188aeab43919fc0e1f6e261c0026ae367253 原字未改。本次不重复科学数学证明；原输入/资源 peer e153b49ef694fa8b8819b7c3c0d2413ad426dc54 与交付 89f6567c95318123e02fbf42aa14c4e5948b9a25 继续保有其原范围。

## 正常运行与身份

- 普通 push、固定已有 research 分支、仓库、run_attempt=1、workflow SHA=event SHA；没有 workflow_dispatch 或重试代码。source event 与固定数据 fe66932432d7967e2e50e3b19487f3f2a215a502 分账。
- immutable checkout/setup-python/upload-artifact 原针，CPython 3.12.16；固定五个工程输入与 RUN 绑定，科学/INPUT/publisher SHA 另硬核。preflight 从 INPUT 正确的 role.relative 及 transport.relative_path 推出十个实际文件，逐 size/SHA 核合计 4,279,339 B。八个 train WAV 与 bank/failed59 范围不纳 recovery44 开发媒体。
- 只有一次科学调用和一次后置纯字节 publisher。科学单步 600 秒、原 source 540 wall/480 CPU work、590 alarm/550,551 CPU/1 GiB AS 保持。独立 publisher 120 秒 step、110 wall/100 CPU work、115 alarm、110,111 CPU、256 MiB AS、8 MiB FSIZE/64 FD/nice 至少 15；whole job 15 分钟。没有 cgroup、硬一核或 RSS 等价声明。
- stdout/stderr/exit 原样保留；不存在 exit file 为 UNKNOWN。publisher 只在科学步骤结束且 preflight/Python 成功后运行。普通 artifact 在 failure/partial 路径仍 always 尝试，整体取消/超时不能保证留全，不能据此重试科学。

## 原件与双流

publisher 只接受 16 个已知平铺名字或其实际非空前缀；父目录组件、NOFOLLOW、regular、nlink=1、七字段 stat 的前/打开/后核和全 SHA 均保留。完整声明必须有 source exit 0、16 件、manifest 自身除外的 15 条完整唯一映射、每件长度/SHA/总量吻合、无 unbound partial。该声明是保存数据边界，并非独立科学正确性认证。

实际原件先逐字 ZIP_STORED，固定元数据、无 ZIP64；逐项解回 CRC/全 SHA，随后再读所有原件确认版本/原字稳定，才输出 NDU_SHARED_Z_ZIP。8192 B chunk 的 offset/length/SHA/base64 与全 ZIP header/footer/chunk 数完整；原 ZIP 日志可在随后 XZ 失败时独立闭合。临时 ZIP records 在 LZMA 分配之前释放。该释放不构成实测 RSS 保证。

原 XZ 分支仍是 16 MiB LZMA2、CRC64、单流、1 MiB 上限，64 MiB decoder memlimit、ZIP 全字等价和无尾随流；再次读原件不变。XZ 超界时保存前缀并报 UNKNOWN，不能把残缺 XZ 当完整。两条日志共用 10 MiB 实际发出字节账；RAW/XZ 各自需要全部 chunk、整 SHA、footer 才能由接收者认可，emit 完成不等于已被 ROOT 接收。

独立容量复算：16 cap 合 5,192,960 B；STORED overhead 22 + Σ(76 + 2×name UTF-8 长度) = 1,702 B，故 ZIP 最大 5,194,662 B < 8 MiB；RAW 至多 635 块、XZ 至多 128 块。763×(10,924+512)+16,384 = 8,742,052 B < 10,485,760 B，余 1,743,708 B。这里只界两条 framed 流；普通 workflow/terminal 日志另列，未称整个 Actions 日志上限。

PACK_RECEIPT 在 XZ 日志输出之前写入，所以其 log_bytes_emitted 只含此前已发 RAW 字节；最终 END 才报告后续累计。transport_complete 是本地 XZ roundtrip，不是接收证明。ZIP roundtrip/emission 两个字段独立保留；之后异常只把 XZ transport_complete 改 false，不抹去已完整发出的 ZIP。partial 科学前缀可以被完整保存，但 all16=false 且 publisher exit 2；search UNKNOWN/未采用不得升级为可部署结论，adoption 始终 false。

## 精确变更与证据边界

publisher 六处正反重建原字完全相同；workflow 恰两处 publisher SHA 文字替换正反同；RUN 六项身份/日志字段的正反完整序列化同。原八个辅助函数全文字节不变。78 项独立纯文本/JSON/整数核全过，checks Git 2be7f255c93af90f2872570b4563e0ebb8e7f8ca；核对源码只是文字阅读和恒定数据，不执行 Python/YAML 或科学算法。

旧 264 行 publisher、单 XZ wrapper 94b7acda735408b6c70541dd10efec1b471463f8 和草稿 role.relative_path 纠正历史保留。本次只把已批准 RAW ZIP 出口接入既有发布器，未改已冻科学协议。实际科学结论、时间、RSS、压缩率和 artifact/log 接收完成均待正常原作业；本 peer 不填写这些未知项。
