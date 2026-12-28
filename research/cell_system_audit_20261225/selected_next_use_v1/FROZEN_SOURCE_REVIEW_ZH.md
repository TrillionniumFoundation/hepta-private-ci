# 原 selected owner 的一次独立消费一致性资格

本包是静态候选。没有运行 Reader、模型、native、求解器或 Rust；没有读取标签或 E；没有修改原 V2 研究结果。实际执行和 Git 写入统一由根代理进行。

## 这个切片验证什么

根已读回实际成功的独立 V2 研究原件。选中的是原最后一个 candidate chunk 的 ArtifactOwner selection：7,898 字节，SHA-256 `52d21652c8b94cd79ba41034c3d9126fd76784fa5e752af5ec3f0e4bc90401da`。旧 INPUT 是 35,853 字节，SHA-256 `448d1f875f3145755a0411881a2bd647697184742b130f130d3bf29bd5667430`；首个 CALL 的原结果是 6,823 字节，SHA-256 `a451733854830e1ca828ba0f09cbeaf90b505470260cf2742a9472b75e8af7a3`。

新程序最多启动一次原已资格通过的 A2 executable，传入 `HeadInput::Owner` 的原 selection。它只消费上述旧 INPUT 的第一条 window。原 CALL 的 checkpoint_before 是零，原得分是 8,235,710，因此可比较新 fresh-state 消费的实际得分。它不重复其他 22 条 window，不重新执行 302 个 V2 Reader，不重读标签，不重新评估 V2 门槛，不宣称新的泛化结果。

旧输入的 clock、run、scope、输出和 transport 均不复用。新调用固定 `phase=next_use`、`checkpoint_slot=selected_next_use`、`ordinal=1`、兼容 A2 的 `learning_generation=2`。后者不是新增训练代数或 StudyChain 闭合。

## owner 和 CURRENT 的精确语义

原 A2 的 Owner 分支首先实际调用 `ArtifactOwnerCurrentReaderV1::open_existing`，验证旧 CURRENT、原 manifests 与原 payload；它在该读操作前后读取并核对原 CURRENT 返回值。新程序检查真实保留的 `ORIGINAL_OWNER_READBACK.json`，不从 `SELECTED_HEAD.bytes` 重造旧授权。

随后原 OwnedChunk 入口按原实现，在本次新输出目录建立 canonical Reader 所需的新 ArtifactOwner 和参数 owner。普通 Reader 的真实 checkpoint、双端 CURRENT 观察与原 journal 继续由原 `raw_projection` 和原 A2 checker 核验。本包不会把这一步说成旧 CellParameterOwner 的恢复。

控制器还对旧 ArtifactOwner 目录的 regular 文件进行有界完整前后取证：最多 128 个目录项、单文件最多 1 MiB、全部文件最多 8 MiB，拒绝 symlink、hardlink 和特殊文件，并传播目录扫描错误。它比较文件字节和设备/inode/size/mtime/ctime/mode/nlink。该比较是两次观察，不是跨进程 atomic snapshot，也不是历史持续不可写性的证明。原已结束 V2 job 的 durable exit 和 exclusive root writer 是本实验保留的环境前提。

## 从首次起始采样就固定的 120 秒预算

入口首先调用原 `prospective_start.capture()`，立即固定 `hard_deadline = first_start.monotonic_ns + 120_000_000_000`。原件校验、source 校验、runtime owner 绑定、phase、子进程、验证和结果写入都受这一个截止值的完成条件约束。根的实际 h job 必须为 1 CPU、2 GiB、180 秒，其中最多 60 秒保留失败和终止尾部。外层 stdout/stderr 没有宣称硬字节上限。

`NextUseSession` 复用原 1200 秒 ledger schema 的初始化等式，但 `deadline_ns` property 从对象建立起一直返回 120 秒值。原初始化对 1200 秒 deadline 的赋值只由 setter 验证并记录为兼容值，不能变更可执行 deadline。初始化的 `original_used_ns` 只是真实 admission elapsed，不添加虚构的 1080 秒。任何实际 Phase、输入 clock 或 process_once 都使用 120 秒截止时间。

没有重复尝试、失败后补调用、恢复旧 unit 或续用旧预算。子进程失败、超时、结果缺失、额外存活进程、投影失败和 deadline violation 都保留原 phase/输入/日志/成本；不把没有确认的工作记为零。原 process_once 的异常尾部语义保持，完整 h 进程终止和 durable terminal 仍是根必须核对的条件。

原 source staging、静态组装和更早的研究成本不是该控制器 120 秒区间的一部分，必须保留各自原任务证据。新结果明确区分原 phase 成本、从本次起始采样算起的 gross wall/tree CPU、最后结果写入后的观察，以及需外层 h 原件覆盖的 stdout/fsync/退出尾部，不据此重算或抹去旧失败。

## 文件和 source frontier

新增五个模块：

- `selected_next_use_contract.py`：固定原件 pins、唯一调用身份和预算。
- `selected_next_use_gate.py`：新 GO、原 V2 durable terminal、实际 scientific selection、旧第一条 window 与完整 source frontier。
- `selected_next_use_access.py`：控制器的一次性 Popen 审计和禁止标签/训练/native/外部写入的限制。
- `selected_next_use_runtime.py`：原 UnitSession 的窄子类；一次 Owner 调用、前后原件和实际得分核验。
- `selected_next_use_entry.py`：新 runtime owner、独立预算、全成本和失败原件。

完整新 source 为原已冻结 95 个成员加这五个模块，共 100 个。原 95 个成员逐字节不变，包含原 runtime_measure 的全扫；本切片没有启用 retained 缓存，也不宣称 fence 资格已经通过。`FULL_SOURCE_MANIFEST.json` 应在新 source 根保存为 `SOURCE_MANIFEST.json`。

远端新 source 根的实际 regular 文件集合必须恰为完整 manifest 的 100 个成员，加 `SOURCE_MANIFEST.json`、`contracts/EXECUTION_INPUTS.json`、`contracts/ROOT_GO.json`。不要混入旧 pyc、额外 Python 文件或 staging receipt。staging receipt 可放到另一个新证据目录。

`references/*.original.json` 的 11 份原件来自根的实际 `.text`，按原 UTF-8 字节复制并核对 bytes/SHA；没有先解析再序列化。它们是审阅材料，实际程序仍读取固定原路径的原件。所有涉及大整数的原科学 JSON 保持原字节。

## 根的准备与唯一执行入口

`EXECUTION_INPUTS_TEMPLATE.json` 和 `GO_TEMPLATE.json` 是惰性模板，当前不是 GO。根完成 source 审阅和新路径实际 staging 后，只填新 source_root/source_manifest、study_id、output_directory、transport_root，再按实际新 INPUT 字节填 GO 的 execution_inputs_sha256/source_manifest_sha256 并将 status 置为 GO。原件 pins、scope、profile、expiry 和旧 binary 均不改。

建议新的路径（准备时仍须实际确认不存在）：

```text
source: /home/qian-qi/hepta-cell-fcf2-selected-next-use-source-20261225-v1
output: /home/qian-qi/hepta-cell-fcf2-selected-next-use-result-20261225-v1
transport: /tmp/hcf2-sn-20261225-v1
study_id: cell-fcf2-selected-next-use-20261225-v1
host: rog
```

实际入口只供根运行一次：

```text
/usr/bin/python3.14 -I -B <new-source>/source/selected_next_use_entry.py
  --inputs <new-source>/contracts/EXECUTION_INPUTS.json
  --inputs-sha256 <actual-input-sha256>
  --go <new-source>/contracts/ROOT_GO.json
  --go-sha256 <actual-go-sha256>
```

先固定 h request 为 cpu_quota_percent=100、memory_max_bytes=2147483648、timeout_seconds=180。使用新唯一 idempotency key，不自动重试。本程序绑定实际原 h runner 与实际 Python，不能从其他环境伪造 runtime owner。

## 接受与拒绝

成功需要实际 `NEXT_USE_RESULT.json`、最后 stdout JSON、唯一 phase 的完整原 A2 工件、成本 rows、原件一致性记录，以及外层同一 job 的 exit.json/exit.witness.json 和完整 durable 日志相互对应。返回值本身只标为等待外层 durable exit。根必须确认没有 `NEXT_USE_FAILURE.json`、没有 UNKNOWN phase、无剩余子进程，并确认原 profile/selection 仍满足原 expiry。

若任何 admission 发生在新 output 创建前并失败，h 原 stderr/退出仍是原失败证据；不会为制造内部结果而改写旧目录。若创建后失败，新增失败文件保留已知 records 和未闭合 reservations。没有实际执行前，不得将任何模板或静态 AST 通过写成资格通过。

Python audit hook 只是本次冻结控制器的防误用条件，不是 OS sandbox。它保留 Popen 对真实非 symlink `/dev/null` 的非创建、非截断 O_RDWR 例外；不放宽旧原件写入。旧 A2 源码和独立 root writer 的约束仍是实际执行前提。这个切片不授予部署授权、自动训练权、未来适应性保证或 RSI 完成声明。
