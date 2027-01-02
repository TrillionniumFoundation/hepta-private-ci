# ACT 生产资格控制 R0：独立静态审阅

## 结论与范围

固定完整 transport：`e9290702af40e6d73e9ebd76167ef1ee9c0cba5d`，仓库 `TrillionniumFoundation/hepta-private-ci`。运行 capsule manifest 是 `14adca9a3c127aae6e1662c8c273bf8ed2a379d0`，5,231 B，SHA256 `ee27aaf246a117da6da652bc545925b06415f63190b0cba3e2f39e73aec1d04e`。

本次完整读取两份 Rust harness、14 个实际 controls Python 文件、PROTOCOL、禁用的 workflow 草稿及相关实际 typed/FFI 生产 API、五个纯测试。独立保存字节盘点核对了 capsule 全部 36 件共 2,552,356 B 的长度、SHA256、Git blob 与完整命名空间；没有导入候选控制。另直接读取原数学 ZIP 的四个成员、manifest 和全部 8,633 行，核对 25 条 typed fixture。计数和输入保留范围一致，未发现需要修改原数学 Core、原结果字节或数值断言的新问题。

在 root 已发现的 A（最终格式/fix 父像未就绪）与 B（完整 ls-tree 超过控制流上限）之外，本次要求修正以下两个控制边界。它们不扩大数值面板、资源预算或执行次数。本审阅不授予执行资格，不涵盖尚在编写的 R1。

## 1. 必须修正：存在的 COMPLETE ZIP 不等于完成保管

位置：`controls/collect.py` 24–29；`controls/qualification_common.py::seal_tree` 164–182；`controls/worker.py` 中写 COMPLETE_FORMAL_NATIVE 后才写 FORMAL_CUSTODY 的顺序。

collector 现在用 `native.is_dir() and not complete.exists()` 决定是否尝试原 native 目录的部分保管。可是 seal_tree 先以 create-only 创建 COMPLETE_FORMAL_NATIVE.zip，再逐文件写入，之后才执行完整 CRC、成员 SHA、原文件复核和 fsync。任何创建之后、函数成功返回之前的失败都可能留下该路径，却没有成功的 FORMAL_CUSTODY 回执。例如某次 ZIP 成员写入抛出 I/O 错误后，collector 会看到文件存在并跳过 partial capture；最终 CLOSED_RAW 可能只保管了不完整 ZIP，而实际 native 树没有进入产物归档。

这不是数值假通过：worker/outer/最终 workflow 仍会失败。但它违反当前文档“失败后尝试保管实际 partial B3 products”的分支意图，且会失去本来仍可读取的原产物。

最小修订应区分“文件存在”与“成功回执及全件身份已核”。只有完整已验证的 FORMAL_CUSTODY 与匹配的 archive pin 才能作为完成状态。未完成的 COMPLETE ZIP 原样保留；按原固定预算尝试另名、create-only 的 partial archive，不覆盖、不重建 compiler/native、不补造结果。若原预算不容纳完整部分保管，明确记录拒绝和缺口，不能将其标为 complete。该分支在本审阅中未实际触发或执行。

## 2. 必须修正或明确环境前提：外部读者的 signal mask

位置：`controls/verify_download.py::main` 39–41 与 137–139。

当前外部读者安装 90/95 CPU、2 GiB AS，并将 SIGALRM disposition 设为 SIG_DFL 后 alarm(180)，但没有解除继承的 SIGALRM 阻塞，也没有设置/核对 SIGXCPU 的 disposition 与 mask。POSIX signal mask 可以跨 exec 保留，设置 handler 不会自动解除阻塞。因此该文件本身尚不能兑现独立声明的 180 秒壁钟终止和 soft CPU 行为；尤其它不通过本包已显式解除两信号阻塞的 entry/stage_entry。

最小修订是由这个 reader 自己固定并检查 SIGALRM/SIGXCPU 的默认 disposition 与未阻塞 mask，或把等价、可核验的外层前提明确纳入其冻结执行合同。保持原 90/95、180、2 GiB 数值。最终结果写入/同步之后再作一次实际 wall 复核，可使出版尾段口径明确；原 alarm 应持续有效到完整保管结束。这里没有观察到某个真实环境已阻塞信号，也没有执行新 reader；这是冻结执行合同的缺失前提。

## 3. 原数值输入与应用调用计数

以下为读取保存数据后的机械核对，不是重新运行数值算法、资格控制或 native。

| 范围 | 精确数量 | 核对内容 |
|---|---:|---|
| 原 mathematical expected rows | 8,633 | ordinal 连续唯一；原 ZIP 四成员 CRC、manifest SHA |
| 原成功 raw 行 | 8,591 | packed return 96 |
| 原 Core 域拒绝 | 39 | packed return 0xffffffff |
| ABI extent 拒绝 | 2 | packed return 1<<32；仅 ordinal 8630/8631 |
| 实际物理 alias 拒绝 | 1 | packed return 4<<32；ordinal 8632 |
| saved typed ACT | 25 | 全 32 B input 与全 96 B output 等于对应原行 |
| causal ACT | 15 | seed/t1/t64 三个实际 forecast，每个结果接五种 fee |
| 实际 forecast 计划 | 3 | 原 1712 B model 与三个完整 17584 B frame |
| 全应用调用计划 | 8,676 | 8,633 + 40 + 3；无 warmup/retry/新增 IID 样本 |

原 8,630 Core 行和一条 coherent alias 保持原逻辑字节。两条 ABI extent 行原 98 B 上限反例，按明示协议只在对应 source/output 尾部补 0x5c 到 1,048,577 B。这不改原 Core 数学期望；它验证新的共同 1 MiB wrapper 上限。

独立按原保存行的长度计算，计划 RAW_PANEL 为 10,564,786 B，INTENTS 为 10,564,770 B，RETURNS 为 5,420,509 B；最大 intent record 2,097,820 B、最大 return record 1,048,922 B，满足原 16 MiB 流与 2 MiB + 2048 单记录上限。没有调用 panel_codec.prepare，也没有生成/运行新候选面板。

## 4. Raw Rust harness

`harness/fee_act_raw_r0.rs`（Git `77d9e85f343e77aea46f3e148152c9f3721c7cbc`）逐条核 ordinal、完整记录 EOF、2–3 个 allocation、所有真实 range 的上下界；一次 alias 从同一 104 B payload allocation 派生两根 raw pointer，没有构造重叠 Rust slice。空 work 使用独立实际 dummy allocation，所有真实 allocation 均保留前后 32 B redzone。

实际 intent 包含调用前完整 owned bytes，fsync 后才进入 FFI。正常返回后先保留 packed 64-bit status、时长与所有完整 allocation，再检查 expected code 和全部字节。拒绝不能截掉高 32 位。只有完整结束才发布 8,633/8,591/39/2/1 汇总。未返回的已保存 intent 本身不能证明已进入 FFI，也不能在失败时补成一次正常返回。

## 5. Typed Rust harness 与 reader

`harness/fee_act_typed_r0.rs`（Git `fe56d9e1a591c329fb7878c5dac42c97f65d100d`）先执行 25 个原请求，再按 seed/t1/t64 顺序真实调用现有 forecast API，并把各次实际返回的概率交给五种 fee。每次调用仍只有一个；没有通过 native 单元测试再重复这 40 + 3 次。选择的五个纯测试只解码保存材料或调用注入的解释器，没有调用 native。

ACT 完整 input/output/前值/provenance/source/archive 先落盘，再核本次 request、原 96 B reply、purpose 与来自同一次 forecast 的完整 identity。forecast 保存完整 request/model/frame 前后，失败时原 API 未公开的局部输出记 null；不能把该缺口假造为全零或完整返回。

`controls/read_saved.py`（Git `cc2e32d7c560f5a4a5bfc7ae6654c64c572e4832`）另行从原行重建完整 buffer/range 期望，核两流 8,633 个唯一连续记录及全部 redzone；typed 43 个唯一记录按固定因果顺序核全字节与原 archive SHA。它只复核保存字节，不重算 directed-log 数学 oracle。原独立数学来源的正确性不由本审阅重新证明。

## 6. 实际终态与失败口径

当前成功路径要求实际 phase 返回 0、held leader 的完整原组闭合再 reap，worker/source/compiler/输入/正式产物前后 guard，原 pidfd 与 cgroup fd、同 InvocationID 的真实终态及 cgroup empty/stop。collector 的 passed 不足以最终接受；独立下载读者还核 attempt1 run/job/全部必需 steps、artifact API 字节与 digest、完整闭合集合 CRC/SHA 和原 source capsule。未看到把 public DTO 或普通数值返回当作业务 owner 权限。

原 partial 调用记录保留在 evidence，任何失败不进入后续数值阶段，不自动重试。已有安全拒绝仍应如实保留：mutable target/home 扫描若遇到临时条目消失，当前 tree_size 会抛错并使监督失败；这是保守的失败路径，不是完整冻结清单证明。service 异常终态若不能满足原 identity/cleanup 条件，也必须保留 UNKNOWN/cleanup failure，不用 caller 取消或仅路径消失推断已闭合。本审阅没有把这些静态路径描述成实际观察。

## 7. 可复核材料与执行边界

`ACT_STATIC_BYTES_R0.json` 保存全部 36 件原输入身份及上述字节盘点；`check_saved_input_bytes.py` 是独立 stdlib 读取器，只读取原 JSON/ZIP/hash，不导入候选模块、不调用 oracle/compiler/Rust/native。该读取器一次实际 exit0。它不是候选测试或资源/监督器动态资格。

源码候选未修改；原 R0、A/B 拒绝事实保持。此次 review：候选导入 0、候选执行 0、Rust 编译/测试 0、HIA/模型/native 0、dispatch 0、ref 0。此前消息中“15 controls”是人工计数笔误，最终实际目录核对为 **14 controls**，以上完整审阅范围以本表和 36 项 manifest 为准。
