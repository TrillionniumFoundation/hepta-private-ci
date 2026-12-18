# Desktop V5 固定 wheelhouse 独立静态复核

## 固定阅读范围

- 完整源码：f339243012fe0b7375f57d26f5718e371c3d6f5b，491 行 / 27,823 B，SHA256 625a5bd30a70b07deaef756644e3b8b933e3e0f42b7eecfb582a756c969622e4。
- 完整锁：428f7aa039ed5ad9874e94c6322aece579628b19，53,917 B，SHA256 c772eb3e27f65dac718c10edf74c2b89447ad17f47587f6845bc30db8b015621。
- 协议 375c480ce1de9226309be9c4066a20deed81dedc 的 69 行全文。
- 本次从 Git 实取 metadata 原 stdout 604b926f698ea01cf91c3df9a8b420cf1a2a66ed 和 V4 原 receipt 0dda8be9979646331011a20246cc30504f01ac3a；分别完整核 112,477 B / 13,624 B 与其声明 SHA。
- 仅读取、JSON 字段比较、文本差分与哈希；0 H、安装、候选执行、AST/import、模型、refs。

## 独立映射核验

1. 实际 metadata 的 metadata_complete、dependency_closure 均 true；38 包，failures/dependency_violations 为空。
2. 逐项将锁内全部 24 wheel 的 name/version/filename/URL/bytes/SHA、METADATA bytes/SHA、Requires-Python 与完整 Requires-Dist 字串同原件比较，全等。
3. 逐项将全部 14 reused_metadata 的版本、原 METADATA 身份及依赖字串同原件比较，全等；并非只核总数。
4. 14 reused_records 的原 RECORD bytes/SHA 与 V4 实际 receipt 的逐包字段全部相同，版本也同。V4 receipt 的 environment_prepared=false 保留。
5. 新 wheel 总量 55,350,765 B、最大 29,627,860 B、24 个名字唯一，都是本次锁的实际字段和。
6. 此处没有重新执行 marker 库或重验 V4 的 16,608 个安装文件；38 包闭包状态引用实际 metadata 门，新的源码又在运行时按本机 marker 检查。

## 源码审查

V4 的 need/check/identity/save/absent/cleanup/run/stop/wheel_url/resource_state 十段函数逐字相同。
复制路径保留原 RECORD→旧字节/hash/stat→新副本独立 hash→原子发布；新增实际 RECORD 与 METADATA pin。
仅移除逐文件 fsync，flush/close 与每包 ledger fsync 仍在；没有把快速复制变成掉电耐久主张。
新固定 lock 本身 O_NOFOLLOW、长度/普通文件/前后 stat/完整 SHA 都核；38 版本、tags、活跃依赖、额外 URL/extra 和重复 reused 拒绝条件已全文核。
一次正常 pip download 使用固定 direct wheel URL、no-index/no-deps/only-binary/hash；不运行 floating dry-run，不重下载 Torch/TorchVision。
新 wheelhouse 精确文件集合、全部 size/SHA、唯一顶层 METADATA 与此前完整正文身份匹配后，才生成离线路径 hash lock 并 install。
最终 pip check、全部 39 个 distribution（38 加 pip）精确集合/版本及十个 Transformers 源 Git ID 门保留。
原子文件发布、source/lock create-only 所需身份没有被元数据声明替代。首次网络 URL 已核；正常 pip 的内部请求与重定向仍需真实日志，静审不冒称完整网络 trace。

## 资源和未闭合项

- 原 840 秒是入场/循环 checkpoint，命令 wait 使用剩余窗口；最后 hash/receipt/清理不是同一个严格 840 秒全过程。900 秒外层必须实读 ROOT 的真实回执。
- 4 GiB / 1 CPU 依赖本次 cgroup 叶节点与可见祖先实际检查；空闲 16 GiB 仅观察，未预留。
- FSIZE 入场所核是最大新 wheel；旧复制源仍各自受实际 RLIMIT 和逐文件错误约束，不据此声称全复制必成功。
- 8 MiB 是最终 receipt 之前 evidence 的事后门；最后 receipt 另有 2 MiB 门。不得把全部文件/venv/wheelhouse称为 8 MiB 硬限。
- 原件/partial 保留、group_absent 与 unsafe 标记保持；硬取消仍可能没有最终 receipt。
- 安装成功、ABI、权重、encoder 前向和科学质量均未由本审阅证明；V4 失败不能被 V5 候选覆盖。

结论：当前全文与原件映射范围未见静态阻断；可供 ROOT 对固定新身份作一次正常环境准备决策。仍须实际终态、receipt/runtime_lock 和完整小原件验收，不代表已执行成功。
