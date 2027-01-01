# CoreTab 单一官方 fixture：正式 Colab CPU 兼容路线与封套

本稿未执行 build、forward、AUC 或第三方科学包导入。旧 v2 科学观察器不改；变动仅为已观察环境绑定、实际云资源合同与原始输出传输。固定入口仍是官方 churn_split4 round02 的 `evaluate(..., full=True)`，6 builds / 5 forwards / 6 AUC / 0 fit。16 个原始输入仍为 148056 B，manifest SHA 7780b1c128b7a24e642224c34acc1a5c963fe166551b990c5508985eb38d9c3b。

## 环境与预先选择

已完成且正式释放的 metadata-only Colab CPU job 为 4377e25c-efb2-45d0-b0ef-0cc8e6bf2762。读取 /usr/bin/python3（realpath /usr/bin/python3.13），Python 3.13.18、NumPy 2.4.6、pandas 2.2.3、SciPy 1.16.3、PyArrow 23.0.1；四包 METADATA/RECORD 原字摘要全部绑定进协议。原 metadata 2454 B、SHA 734f5678de0a810df507eaad191e7400045d4b19d5816290d7a97e580367bbe2。包版本满足项目最低版本，不等同作者 3.13.12 / 2.5.4 / 3.1.1 / 1.18.1 / 26.0.1 锁。

根已批准在任何科学调用之前选择 OFFICIAL_COMPATIBLE，不安装 119 MB 锁环境。原官方 assert_allclose(rtol=1e-9, API 默认 atol=0) 与 CV 容差仍是兼容门。严格作者相等检查、完整 F64 word 差、pre equality、fold/pooled AUC 差均另报；不能以兼容通过宣称原锁环境数值复现，也不会在失败后换标准或换迭代。

## 单 PID 执行与真正资源界

正式 router 使用新的独立 CPU request `wsp0b80-coretab-churn-round02-compatible-v1`，仅依当前账户 admission 分配拥有的 runtime/kernel；不附着已释放 metadata runtime、不操作旧 risk-support UNKNOWN、不自动轮换账户。正规 plan→execute→inspect→collect/release 全链保留。

`cloud_bootstrap.py.in` 只解码固定公共源码/fixture、逐字校验 19 个 staged 文件（16 原输入、manifest、执行源、冻结协议）并 create-only 写入 `/content/hepta_coretab_churn_round02_v1`。然后用 `os.execv` 进入 `-I -B run_fixture_once.py`，保持同一 PID/进程组/已用 CPU。不是再开一个科学子进程或双算预算。bootstrap 和 main 均仅允许单 CPU affinity、nice=15、RLIMIT_CPU hard10s、RLIMIT_AS2GiB、RLIMIT_FSIZE512KiB、NOFILE64；线程环境为全1。科学前再次核 Python、四包完整 metadata identities、孤立解释器和全部输入。

科学 main 原独立20s guard继续覆盖保存、archive、fsync及最终stdout flush。正式 Colab runner 请求30s进程组 timeout，覆盖 bootstrap+exec+main+解释器退出；bootstrap25s alarm被科学20s alarm替换，不能额外声称整个事件25s。实际云路径没有1GiB内存cgroup：删除该未落实宣称，2GiB地址空间是进程硬界，峰值RSS只报告。ROG H gateway 的 CPUQuota/MemoryMax仅约束管理CLI，不冒充云科学进程限制。

## 原始结果与失败保存

科学原输出继续由原 2MiB writer 逐次预扣、每文件≤512KiB、终末留96KiB。新增 ZIP_STORED transport artifact `CORETAB_REPLAY_OUTPUTS.zip` ≤512KiB；在写 archive 前强制“全部原输出+archive+bootstrap原receipt预留4096B”仍≤同一2MiB，且两个额外文件计入128文件界。没有扩大总体工件输出预算。原公共输入/source staging另计固定≤512KiB；正式stdout/stderr日志单独由router收取，不冒充writer共享磁盘硬配额。

归档复制已保存字节，绝不调用 build/forward/AUC。archive每成员固定时间戳、完整保留输出manifest、调用账本、6套网络/pre、五fold及OOF logits、数值profile和失败。生成后完整字节读回、fsync。若 source/protocol preflight失败，bootstrap或main保存小失败artifact；硬kill或不可恢复I/O时可能来不及归档，必须以原job终态/缺失artifact/原日志报告失败，禁止重跑补成功。

RESULT.json是终末保存前快照；archive/fsync/stdout之后的任何失败仍由真实非零exit否决。完整科学通过还要求正式唯一job durable success、所有文件字节与manifest核对、counts齐全、原兼容门通过、owned资源释放。没有新test或能力升级宣称。

## 可审文件

`V2_TO_V3_SOURCE_DIFF.txt` 是科学观察器唯一差分；`cloud_bootstrap.py.in` 为完整执行封套；`build_cloud_source.py` 仅做本地机械打包与AST解析，不导入上游；`CLOUD_PAYLOAD_DRAFT_MANIFEST.json` 列出 draft source/payload/19文件的完整摘要。`cloud_entry.DRAFT.py` 是尚不可执行的完整封套。最终只在静审无阻断后变更 protocol 的状态与 route.qualified，机械重建 frozen entry，保存根批准记录与正式 intent 后一次执行。

## 正式 source 容量修正

独审发现 V16 validate_provider_intent 的 Colab source 上限为262144 B；未执行的双base64稿347385 B超限，保留于pre_review_uncompressed_v3。最终仅将公共JSON封套改为zlib+单base64，压缩输入≤192KiB、解压输出≤512KiB，并强制decoder.eof、无unused/unconsumed尾部、原payload SHA及全部19文件SHA。机械生成器必须实际检验最终source≤262144 B，不能拿一般2MiB MAX_SOURCE或512KiB payload帽代替该provider限额。科学源244ef73b…及16输入不变；压缩只用于传输，不运行科学调用。
