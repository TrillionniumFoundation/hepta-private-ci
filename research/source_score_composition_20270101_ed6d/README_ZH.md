# Native history → Memory → canonical scoring：已验证组合

此分支从固定 2448f2b538120938a0441955357dc4666dc6ae40 建立。48 个源码后像与实际 Cargo/Bazel 锁完整保存；它组合此前独立审阅的 Memory004、实际 effective request、Objective handoff、Native settled sidecar、历史 join 和显式历史输入 profile。已有默认关闭和原 owner/独立 artifact selector/评分资格保留，没有安装新 daemon、训练授权、自动模型采用或改变 model-only 身份。

关键行为：已实际完成的 canonical 决策请求由 runner 交回 State，后续原 ScoringCommitment 使用同一成功消费的完整请求；缺成功评分阶段拒绝。历史输入来自原持久 RunStart/原 admission 和已 settled 的 Native 观察，供另一个明确绑定的后续 run 使用；不把当前终态反填当前 pre-action 输入。侧车保持 DENY_ALL。完整历史正向 pipeline002、独立 materializer002、Q12 profile001 不在本 48 源中；Memory004 原 memory_model_control 在范围内。

## 实际验证

原固定完整项目命令：

```text
just test --locked -p codex-hepta-agentd -p codex-hepta-infer-worker-host
just fix --locked -p codex-hepta-agentd -p codex-hepta-infer-worker-host
just fmt
```

project-tests-004 实际 566/566 通过，6 skipped、29 binaries。Agentd 368，host 198；没有把重复方法或以前 772/189/243 计入这 566。原日志只有总 skipped=6，没有逐项 SKIP 名称，故不补造。实际 native wall 768.899319379 秒。随后 scoped fix 416.077733716 秒、fmt 0.866937153 秒，均真实 exit0。依 AGENTS 不在 fix/fmt 后重测。

受测身份为 composition005（完整来源 blob 0498e36a727ccff4b3e47142fecab199480749ea）。fix 只在一份测试中删 needless borrow 与最后使用的 clone；fmt 改 22 文件。85,219 字节最终差分已完整静审，63 hunks 严格回放，48/48 最终 SHA 与原 fmt RESULT 相同。最终字节并不冒称受测前字节。源码、完整结果及两段差分附在本目录。

真正的 cargo-lock 与 bazel-lock-update 已执行；CLI 从相同生产源码构建并逐字复核复用。MODULE.bazel.lock 是真实生成结果，没有手写锁。Clippy 原警告完整保留，exit0 不称无警告。

## 失败与费用边界

project-tests-001 live du 失败，根因未捕获、0 测试；002 监测暂停条件误拒不同 PGID，0 测试；003 原 Rust test 编译发现两个 undeclared pretty_assertions 导入，exit101、76.514487713 秒、0 测试。之后静态完整扫描269份 Rust/Cargo 找到第三处同类 host 导入；三个测试各只删这一行，断言与权限不变。004 是明确新资格，没有覆盖原失败。

测试工作 unit 配置4GiB/CPU100%，外控制 unit128MiB/CPU10%，合计上限配置4.125GiB/CPU110%，并非整机CPU1/4GiB。实测工作 memory.peak=4,296,011,776B，memory.max events=97,509，OOM/kill=0；保留真实峰值及 swap压力，不能把配置值说成精确观察上界。完整控制成本、资源和清理在原 RESULT 中；各阶段内部 wall/CPU 不等于整个机器总费用。

## 原件

完整694文件归档（63,157,661B未压缩）：
final-delivery-001.tar.gz，9,940,857B，
SHA256 7ec28f398a036b3743951873f601644b4c431988c0db196054312c310a5bf60a。

Mac持久副本：
/Users/qianqi/hepta-source-score-final-20270101-ed6d/final-delivery-001.tar.gz
P4持久副本：
/home/alex/work/hepta-source-score-combined-ed6d/final-delivery-001.tar.gz

原测试 bundle d5513b9eb40f6ae88a941513b3b9de0c1c9a3ea0；
原 fix bundle d828b2177d54138e93147cadfc2443cc454fede7；
最终48源 bundle 4036ba428bbc917ddd618f6162e9620d0616fada。
归档包含原16目录、所有失败、source-freeze、运行器和资源原件；现有CLI/target ELF保留原机，没有为打包重复构建或删除。

本次只取得上述完整项目门的有限资格，不是自然用户任务收益、持续在线训练、独立来源签名新授权或 foundation model 训练证明。远端CI/最新main合并身份另行观察，发布本身不证明CI通过。

## 源归档的无损压缩存储

完整48源内容保存在 [FINAL_SOURCE_BUNDLE.json.gz](FINAL_SOURCE_BUNDLE.json.gz)，为gzip压缩的原JSON字节。原JSON为681997字节，超过仓库既有512000字节单文本文件门；压缩文件为134918字节，符合该门，无需修改allowlist或阈值。

解压后的SHA256为2e89ca5eac1aa88ecab1670d29524419c718c9ba1c9e7895751416471e2ea88b，Git blob仍为4036ba428bbc917ddd618f6162e9620d0616fada；压缩文件SHA256为b6c7b56162cf96a6516b665724ca08d062c804944316f1442214f9de8648ea86。已逐字解压回读，原schema、48份源及其全部资格字段不变。上述历史资格和manifest均指解压后的原内容。

需要程序读取时，先在临时目录解压该文件，再按原JSON schema读取。旧未压缩文件仍可在80bcd725e6f63c47dd23ec49f16b568b643adb12提交和既有完整归档中取得。此次存储调整不产生新的编译、测试或模型资格。

## 原始标准错误日志的压缩存储

三份原始项目测试和修复日志保存为同路径的 `.log.gz` 文件。解压所得字节与原始 stderr 完全相同，原退出状态、失败诊断和费用均保留；没有再次执行测试或修复命令。`STDERR_STORAGE_MANIFEST.json` 逐项列出原始与压缩文件的长度、SHA256 和 Git blob 身份，历史运行清单中的原始 `.log` 路径仍指解压后的原件。压缩是存储表示变化，不新增测试资格。
