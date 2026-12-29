# 原版更新提议与类型化历史的验证计划

**[已验证]** 本地重建了 neuron 源树身份和预期测试登记名称。**[已实现]** 远端驱动已固定，首次原生结果须单独以运行回执为准。checked421.json 只核验计划和旧 P389 记录，不是本次原生通过凭据。

## 来源与范围

基准提交为 3d15d49fd56e5d20957f05c3a8882fa4881605c2，本次固定目标为 fafda0b3fd1d593c5483574316be414ce3ef801f。来源索引 79 项，SHA-256 为 86e816346b05f7636d7bb0b8de32bd7dd48e46fb62393d040b543f0c467bb9fc，其中 codex-rs 只有三个 Rust 对象，合计 31,217 B。脚本先复用 P389 的元数据重建过程，从 P196 文件树、P366 修订和 P389 更新得到 112 个顶级项。再核本次三份 Git blob 与 SHA-256，替换两件、新增一件，重算 113 个顶级项组成的 Git 目录树。该证据依赖已取得的路径清单和提交映射，不能单凭本地投影证明 GitHub 分支头当前仍未变化。

| 项目 | 身份或数量 |
|---|---|
| 基准 neuron src | 0ca9bb58f76c68bac74128ca8c524cce7d6a21fb |
| 新 neuron src | b4f371b24ff93f8bbd0d25852c62f5e3b48079d4 |
| infer-core src 保持 | e7ffd74e3f09e3df7035a09dc55693217f75dce6 |
| lib.rs 保持 | 06f220c2d3d60d7c97dcbe84c5f3961a01d474ed |
| 预期 rustc dep-info 输入 | infer-core 14、neuron 115 |
| 预期库测试登记 | 旧 344 + 新 3，共 347 |
| 预期登记文本 | 32,036 B，SHA-256 0a0d612d1bd56eb851b345e29d49df2da9ad4461b7af32610ce4a9798b3bd1a3 |
| 精确选择 | 既有 95、V2 8、类型化历史 2、新提议 3，共 108 |
| 不在本轮执行 | 239 个库测试键及全部集成目标 |

编译前逐路径核对原始 blob，写入只发生在临时副本。编译后检查全部 libtest 登记，剔除三项新增名称后仍须完全复原原先 344 个键。无忽略项才运行四组精确选择，每组单线程。检验时重算选中键、实际通过行、过滤数量、每阶段返回值、原始输出长度和摘要。P389 的运行不计为新版通过，P392 的集成六项也不沿用。

## 正常功能边界

cell_update.rs 第 69 行起的提议入口使用定义、当前快照、学习器和请求。三个新增原版测试在 cell_update_typed_journal_tests.rs 第 333、340、358 行。它们复用现有 V2、绑定角色的 V2 和混合分区的夹具，检查 NoUpdate、合法候选及不适用输入的约定返回值，并比较提议前后和重开后的快照、日志及见证记录。测试所用 RecordingLearner 记录并返回预设结果。预算、执行步数、耗时与峰值是夹具中的声明，不能当作实测训练性能。没有真实权重学习、模型采纳、权限变更、生产发布、独立共识或跨节点执行。

## 运行入口

与 P389 一致，授权设备内新建私有临时目录，按下表平铺。不要将私有输入文件纳入可分发包。

| 来源 | 文件 |
|---|---|
| P366、P389 原始支持 | driver.py、pre.py、plan.json、extend.py、upstream389.py、upstream_plan.json |
| 原有私有投影 | payload.gz、upstream389.gz |
| 本次 | native421.py、plan421.json，以及 private/delta421.gz 平铺为 delta421.gz |

增量压缩包只供本次受控环境。gzip 字节 6,367 B，SHA-256 为 51ab06844edb71a20eea3ba8076a076cd35869fecc22980d26e03c2ed8798034。解压后是带文件名的确定性 JSON，32,354 B，SHA-256 为 4af510c660d9c90298e42452e9a8c276a5b8a95c7f684cf12fe3bed220ccdf2d。驱动以解压后的内容及各路径独立校验为准。

```sh
python3 -ISBO native421.py "$P196_ROOT" "$TARGET321" > native421.json
```

保持原 P366/P389 的预检和 bwrap 挂载约束。原源码、依赖、脚本只读，沙盒断网、环境清空、临时目录使用 tmpfs，CPU 亲和度 1、低优先级、负载低于逻辑 CPU 数的 1.15 倍、可用内存大于 16 GiB、临时目录至少 1 GiB。沿用 Rust 1.96.0 与固定依赖，直接 rustc 编译，不运行 Cargo、不刷新注册表。外层上限 300 秒。运行后核 Cargo.lock、源树、测试映像。脚本可能以进程退出零输出 complete=false，必须验证 JSON。未完成时保留该回执，不作成功登记。

## 离线复核

仅复核计划和记录时不需私有压缩包。与旧支持文件同目录时，另需 base.json、ordinary.json、native389.json；当前工作区也支持自动读取同级 bundle415/typed_trace。回执中 upstream_* 字段固定保留 P389 中间层，target_commit、target_plan、compiled_source、final_source 与 delta_files 才是本次最终投影。

```sh
sha256sum -c SHA256SUMS
python3 -ISBO native421.py --plan | cmp - checked421.json
python3 -ISBO native421.py --verify "$RECEIPT"
```

持有原有受控元数据的工作区还可重新生成计划并交叉核对。prepare421.py 的 --private 参数只用于重建私有增量包；无参数时只输出计划。

```sh
python3 -ISBO prepare421.py | cmp - plan421.json
```
