# 39 包科学环境恢复前置观察：独立静态审阅

结论：PASS_STATIC_FOR_BOUNDED_OBSERVATION。本次固定输入、305 行观察源码与正常请求的范围未见静态阻断；这不是环境恢复、wheel 可用性或实际运行验收。

## 1. 冻结身份与实际阅读

完整源 ed49c67982ccf96744e526e1490ba98260ddaa00，305 行／16,249 B／SHA256 b25078e99745f040bcf3170f5d0e674f63c8773d723eb4f78a48f5267533dcc3。
完整协议 7929d874edeab799186efbd925e1b0bfe3965abf（49 行）；INPUT 6aeb451d65484fe8d1864d7b0c88e2d9d0326d25、PROCESS 65923ebc3ecfd78efc7ce9e44fa173e81bc36bbb、CREATE 08840e8e4564423e61b00b5737d17f65098f5f2d 均实际取原字核对。
独立身份及机械接线记录：5b26d9d1c0db9a71db281f55e2b2d69c9304e047。CREATE 的 base64 解码为完全同一源码；PROCESS 的路径、源码 SHA、输入 SHA 与完整 stdin 均逐字吻合。
三份内嵌原文另从 Git 独立取回：metadata 604b926f698ea01cf91c3df9a8b420cf1a2a66ed、runtime lock 2e57ba51cea8f9188b8099881d92517a9f99a4bc、reuse summary bca233918a98910bb50f542bd5bf998c882a2e49；全部原字符串相等，未重编码历史大整数原件。
14 旧包＋24 原 wheel 名称唯一，逐版本与 39 包锁及 pip24.0 对齐；14 reuse 项一一对应。1067 个兼容 tag 唯一且首项正确。没有重做历史 marker 闭包或历史安装。

## 2. 本地观察与官方来源

只读取冻结的 24 个 wheel 路径，声明总大小 55,350,765 B。存在者要求完整 SHA256、唯一顶层 METADATA 的原大小／SHA、单链接普通文件及读前／fd／读后路径 stat 一致。
这不会把目录 listing 当完整文件核验；missing 是本次观察允许报告的状态，not_verified 会阻止 complete，因此 complete 也不代表全部 24 个 wheel 仍在。
14 个原 RECORD 合计 1,719,533 B，最大 1,321,858 B，均小于逐项 2 MiB 门；读取后核历史实际 summary 身份，再保留全文。RECORD 存活不证明 package body 存活。
旧 source METADATA 若仍在，只观察和记录是否匹配；不把该信息当恢复副本。公开新侧件对这 14 项须完整 size／SHA 等于历史 METADATA；pip 的新官方身份另列。
12 个非 Torch 旧包加 pip 使用固定版本 PyPI JSON；两个 CPU 包只取固定 +cpu 的官方索引。唯一最优兼容、非 yanked、声明 SHA 与大小门保留；没有浮动升级或 GPU 替代。
新选 wheel body 本阶段均不下载且 wheel_body_verified=false。后续须核完整 wheel 及内部 METADATA、适用原 RECORD 字节，再做独立离线安装；本阶段不代替这些验收。
来源报告 79ff1f625f05e1d5d4dadc83726934ea2834794e 已读结构和相关范围；另实取 Torch FNF 原文 a775eae2a2000260f690e2436f7771ecab547fd2 与通用多文件失败 6cfc83c0e805977f7d49aa6b4474be007d1c604f。后者没有被扩称 14 个逐文件缺失证明。我没有重新观察远端当前磁盘。

## 3. 生命周期、资源与失败保全

PROCESS 固定 /usr/bin/python3.12，-I -S -B -u，desktop，120 s／268,435,456 B／CPU100／nice5；源码另核真实解释器 8,014,048 B SHA、CPython3.12.3／Linux／x86_64／glibc2.39。
95 s 是共用检查点窗；10 s socket open 受当时剩余时间限制。阻塞读取、线程收尾与出版不因此变成严格 95 s 全进程硬界，真实 120 s 外层终态仍须收取。
网络为 13 JSON＋2 HTML＋15 METADATA＋2 HEAD，最多 32 logical calls；两线程、总 16 redirect hops、四官方主机与无 query／fragment 入口限制实际写入。逻辑调用与重定向 hop 分开，不把 HEAD 算作完整 body 下载。
16 MiB HTTP 计数仅覆盖显式读入的最终响应 body，未宣称覆盖协议头、TLS 或重定向内部流量；逐 API 2 MiB、逐 METADATA 262,144 B 门均保留。
新 OUT create-only，保存的证据文件为单层文件名；16 MiB evidence 与最后 1 MiB receipt 分别约束。source/input、原 RECORD、现存 wheel 的 METADATA 与各 HTTP 原文／状态随可获得结果保留。
线程异常会进入 failures；硬终止、容量或写盘异常可能留下部分文件而无最终 receipt，不能从 launch 推 complete。源码没有 fsync／掉电持久保证，本 peer 不添加该承诺。
elapsed／CPU／maxrss 在最后 JSON 序列化和写入之前采样，不冒称包含最后出版的完整成本。当前阶段不填 model、恢复成功或 wheel body 下载的布尔值为真。

## 4. 审阅边界

没有要求放宽输入、资源或改动冻结源码。实际官方版本可用性、当前完整 wheel 身份、deadline 内能否完成均由 ROOT 唯一正常观察及原回执决定。
没有候选 AST、import、执行、H、包网络请求、安装、模型／权重下载、tree／commit／ref 操作；仅正常 Git 读取、原字／JSON 机械核对、create_blob 和全文读回。
原件在 Git 保全，本次未声称已写入本地工作区。
