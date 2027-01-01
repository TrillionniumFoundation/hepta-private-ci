# 公开下载与隔离 wheel overlay：独立静态审阅

审阅只读取源码与协议，没有导入模块、下载对象、安装 wheel、读取现场模型或运行任何前向。

固定审阅身份：

- `download_once.DRAFT.py`：10,198 B，SHA256 `19bb155fd2afff79b663ce1e32c1da595c27ce954b0256eb5d0bc87b4744c4f0`。
- `install_wheels_once.DRAFT.py`：15,223 B，SHA256 `9a2523f77a855ac8165937fe121f11cc4dec0ee46bd006be397c29d4762e15db`。
- `DOWNLOAD_PROTOCOL_DRAFT.json`：1,710 B，SHA256 `14047adbbd1bb9aee248a4496ada4dd7d2d3a03353d078e01ac669ab118a7f76`。
- `INSTALL_PROTOCOL_DRAFT.json`：1,474 B，SHA256 `e402a46989826f937aad23c2febe256b66052abaf8f6b18daf49e6dcd843191a`。

## 结论

对固定的 37 个公开对象与 32 个已锁 wheel，本次静审未发现新的执行前阻断。下载和安装仍是两个不同的单次事件；安装需要成功原下载 RESULT 与最终协议 SHA，当前占位 pin 不能派发。静态通过不替代父代理对最终冻结协议、原下载完成及执行权限的审阅。

下载核源字节、输入清单 SHA、固定五个 base 对象及 32 个 wheel 总量；HTTPS 使用默认校验，明确关闭代理、禁止凭据形式 URL，重定向仅限列明的 HTTPS 域。每对象 O_EXCL／NOFOLLOW、逐块精确字节帽与 SHA，失败保留部分文件和原始 ledger，不改 key 或自动重下。网络数口径须保持“37 个显式对象请求，另有至多 40 次重定向”，不是全部 HTTP 事务严格等于 37。收到的超额探测字节进入 received 账，写入前拒绝；TLS／headers 开销不含在 body 账。

安装只读取已锁原下载；创建新的私有 root/site，不写既有 Torch 或共享包目录。ZIP 路径拒绝绝对路径、上跳、反斜杠和超深路径；普通文件类型、压缩类型、跨 wheel 目标冲突、完整 RECORD 命名空间、逐成员声明长度和 SHA 均受检。展开文件数和总声明字节先计费，再实际写；每文件 O_EXCL／NOFOLLOW。所有 wheel 原字及成员验证完成后，才允许显式导入固定纯 Python `packaging 25.0` 工具链；不运行 pip、build backend 或 .pth。overlay 文件仍为自有可写文件，此结论是“不修改共享安装”，不是只读 mount 承诺。

metadata／文件名 tag 的兼容检查不构成目标 native extension ABI 或模型功能资格。`packaging.tags` 允许其标准库辅助路径；报告应把“无 native 导入”收窄为“无目标包 native extension／Torch／模型导入”，避免误排 CPython 标准库自身的本机辅助实现。

资源与失败口径：下载 30/31 CPU、180 Python alarm、200 H、256 MiB AS；安装 30/31 CPU、45 alarm、55 H、384 MiB AS。最终成功要求 post-flush 资源门与原 H durable 终态。安装 metadata 是 8 MiB 每文件帽，不能写成全 metadata 聚合帽。目录计数检查发生在 `mkdir` 后；固定来源已有字节身份，这不构成本次新阻断，但不能把它描述成严格写前 10,000 目录帽。任何失败仍需保留原 H／partial，不以替代 wheel 或新 key 追通过。
