# Desktop encoder V6 固定轮下载独立静审
## 身份与阅读范围
父源 `5f00bbb0fcc7a9ba9638b98dbac1acef79c2eb4a`，498 行 / 28392 B，SHA256 88b338fcbbafac6da47e5dc65f03169f3998ba09c8dda8578da6631d9dea1f7e。
新增下载器 `ba78d0973a412741aaef4b0087b578aac4865dda`，152 行 / 8039 B，SHA256 48b663b68a738132d4a362489fd8408cc7f4f086856ad1a8c605778f3ca0e21a。
全文读取两源码、协议 `ca783b76e0667cc94851e5aa5ed7d4be5a0d1ec1` 与替换表 `ce7fb36988feecbbc9e2af22e5f07a70f1a4c7bb`。独立从 Git 取旧 V5 `f339243012fe0b7375f57d26f5718e371c3d6f5b`，九处前像均恰出现一次，依次替换后与新父源逐字相同。
本次未重做 38 包来源调查；冻结 lock `428f7aa039ed5ad9874e94c6322aece579628b19` 的 24 新轮、14 复用包与原 metadata/RECORD 映射，沿本人既有 V5 全量核验及 peer `6bcee738f51b8c5657999eae424b3f20d3454392`。lock SHA c772eb3e27f65dac718c10edf74c2b89447ad17f47587f6845bc30db8b015621 没有改变。
## 结论
PASS_STATIC_FOR_ROOT_NORMAL_ENVIRONMENT_PREPARATION。在上述固定输入和既有执行主体下，未见本增量的静态阻断。本人未 AST、import、执行源码、GET、H、模型、安装、编译或 Git ref 操作；本结论不等于环境准备成功。
父先以 O_NOFOLLOW、regular 文件、stat 前后稳定和完整 SHA 核 flat 下载器，再保存同一字节；子再次核本地副本和 lock。空 wheelhouse 与 wheel_reuse_set=[] 阻止从 V5 未观测文件直接恢复。
下载子进程位于原独立 process group。父 run/cleanup/stop 以及原来源、复用、完整轮/METADATA、离线安装检查保持相同，未通过源改动延长 360 s 下载 / 840 s 父检查点 / 900 s 拟外层窗口或 4 GiB / 1 CPU 配额。
## 下载路径与完整性
24 个文件名和 URL 唯一，均为 lock 内 files.pythonhosted.org 匿名 HTTPS，无凭据/query/fragment；URL 与解码后的 wheel 文件名绑定。每候选至多一次 open；所有 redirect 关闭响应并拒绝，无 retry、Range、resume 或镜像。
至多四个网络线程共享 END；每次 open 的 socket timeout 最多 20 s。任一失败设置 abort，其他线程在下一检查点停止；已经通过检查点的在途线程可能继续到下一检查点，不能称首错瞬间全部网络操作停止。
每个新 partial 使用 xb；流累计超过声明长度时先拒绝写入。完成要 size 和 SHA 同时相符，再发布正常文件名；EOF 异常增长至多额外读取 1 B/轮但不写入。55350765 B 是声明轮正文和，不含传输 header/TLS。
失败字段 streamed_bytes_before_exception / streamed_sha256_before_exception 只表示该代码已成功 write+hash 的累计；retained_partial_identity_verified 始终 false，未伪装磁盘错误或硬取消后 partial 的完整身份。
父必须见子 exit0 和 group_absent，随后再次独立完整读每轮 SHA/size，核唯一顶层 METADATA 原 SHA、Name/version/Requires-Python/Requires-Dist；全部满足后才进入 --no-index --no-deps --require-hashes 的本地安装、pip check 与 10 个 Transformers 源针。
## 资源及收件范围
子单调检查点不约束 DNS/内核 I/O 的严格结束；父 wait/进程组清理及 ROOT 正常 H 外层负责真实终态。本审未取得/执行最终 H request，不能独立确认已施加 900 s/cgroup。
下载日志每轮 flush；硬取消可能仅留下原前缀，没有 summary。任何 emit/最终保存失败都不产生成功证明；ROOT 应保存原 stderr、partial、父终态及实际组观察，不把缺失记录补写为成功。
131072 B 是每次 JSON 编码上限，最多 24 行结果加 1 行 summary；4096 B 是每轮所选 header 保存上限，不是 HTTP 读取或 RSS 的精确界。
8 MiB 是最终 receipt 前 evidence 事后检查，最终 receipt 另受 2 MiB 限制；不可合称整个目录硬上限。复用文件不逐个 fsync，字节核验与掉电持久性仍区分。
bootstrap 解释器/pip 不在 24 轮下载锁内，RECORD 复制也不证明原官方 wheel archive 真实性。当前 environment/model/science 准入仍须由实际终态分别取得，不由本静审提升。
