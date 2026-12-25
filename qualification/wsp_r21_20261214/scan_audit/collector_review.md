# October 收集器独立审查

**修复状态：**原审查的六项问题已经在下方指定版本上，经有效 BI5 合成 fixture 独立复验全部通过。机器结果见 [collector_postfix_results.json](collector_postfix_results.json)，复验程序见 [collector_postfix_regression.py](collector_postfix_regression.py)。这不代表真实 October selection/final 已执行，也不代表模型质量已经改善。原始发现与复现保留在后文，方便核对修复理由。

审查对象是 r21 `october/collect.py` 的 SHA-256 `6457bfacaace11a1ea12c707f59eb33b78b2d3a923ba221be9a4575b1a1ca80c`，以及 `test_diagnostics.py` 的 `8df51327dc4ee083ab601b9389bc50f9a91fc70f820558d2e57ee0782236f18f`。以下是该版本的发现，不能自动套到后续修复版本。实现者已收到全部六项问题，修复后须另记验证结果。

审查只读取源码及既有 fit guard；复现使用系统临时目录、合成字节和 mocked HTTP，没有真实网络调用，也没有读取真实 stage1/stage2、行情、checkpoint 或 final 样本。只读分析也检查了固定 BI5 decoder：损坏 BI5 会中止解码，所以“坏缓存标成完整小时”和“成功产生完整阶段”不是同一个问题。

## 已复现的六项问题

| 优先级 | 位置与发现 | 实际合成复现 | 对研究可信度或恢复的影响 |
|---|---|---|---|
| P1 | `verify_freeze` 接受任意非空文件列表；`run` 对前阶段只做 `is_file()` | 无关文本的合法哈希被接受；本地 `stage0.json` 仅为 `{}`，stage1 仍调用了一次 `fetch_one` | “有哈希”不足以证明 fit/selection 已按原协议冻结，后阶段数据可能在实际前置任务未完成时被接触 |
| P1 | 冻结文件先 `read_text()` 解析，之后另 `read_bytes()` 求摘要 | 在 artifact 读取期间替换清单，返回摘要等于未验证的新清单，而非已验证的旧清单 | 收据记录的 freeze 身份可以与实际核验内容不一致 |
| P1 | 429 停止条件仅在单个 `fetch_one` 内生效 | 两个并发请求：A 返回 429；B 返回 503 后，仍向 `datafeed` 发起新请求，发生在 A 的 429 之后 | 一个请求不换源不能证明整次采集已尊重共享限流；旧单请求测试未覆盖这个分支 |
| P2 | 当前阶段收据存在的检查放在全部取数和生成 NPZ 之后 | 已有 `stage0.json`，仍执行一次 fetch；失败后旁边新增 `stage0.incomplete.json` | 重复运行会再次接触阶段数据，旧成功/新失败收据并存，无法据“最后才拒绝覆盖”认定没有重复曝光 |
| P2 | 原始文件直接写最终路径，写异常无原子提交或恢复标记 | 模拟写中断留下 5 字节；下一次 `fetch_one(expected=None)` 返回 `complete=True`、网络调用为 0 | 后阶段缓存可能永久卡在损坏文件；固定 decoder 会拒绝它，因此尚未证明坏数据能成为完整阶段 |
| P2 | 异常后的完成/未完成状态没有统一持久记录 | probe 失败会写 incomplete，但线程 `future.result()` 异常、解码错误、NPZ 写错误直接抛出；旧 incomplete 不会在成功时按完成状态归档 | 留下哪些原件、NPZ、已曝光小时及使用的 freeze 身份，不能从一次一致的 attempt 记录重建 |

第六项的代码路径与第五项写异常复现相互印证；并未把所有可能的文件系统故障逐一注入。不存在阶段收据时才代表没有成功完成，不能代表从未取到过数据。

## 实际复现输出

原版本的离线诊断在 0.64 秒左右结束，关键输出如下：

```json
{
  "unrelated_freeze_accepted": true,
  "invalid_prior_stage": {"fetch_calls": 1, "incomplete_created": true},
  "existing_current_stage": {"fetch_calls": 1, "incomplete_created": true},
  "freeze_toctou": {
    "returned_unvalidated_new_hash": true,
    "returned_validated_old_hash": false
  },
  "parallel_rate_limit": {
    "new_datafeed_request_after_429": true,
    "outcomes": [false, true]
  },
  "torn_cache_retry": {
    "cached_bytes": 5,
    "hour_marked_complete": true,
    "network_calls": 0
  }
}
```

[collector_review_probe.py](collector_review_probe.py) 保存相同的离线诊断流程，运行方法：

```bash
python -B qualification/wsp_r21_20261214/scan_audit/collector_review_probe.py
```

这个脚本是**诊断复现器，不是修复验收套件**。如果新版本在清单角色检查时提前拒绝旧 fixture，就没有走到 freeze 并发替换分支，不能据此宣称 TOCTOU 已修好。如果新 `fetch_one` 接受 run 级 stop token，并发测试也要改为传同一个 token。最终应在新接口的有效合成 fixture 上重走相关分支；不能把入口类型报错当成对应缺陷已闭合。

## 最小正确门契约

不需要额外“签字”文件，也不需要另创宽泛审批机制。现有研究已经有可复用的对象和身份。

1. **所有网络调用之前检查当前阶段。** 已完成阶段应只读检查或立即拒绝重收；同一根目录、同一阶段只允许一个写入者。目录存在、空文件存在不等于前阶段已完成。
2. **stage1 复用已有 fit 验证。** 调用 `input_guard.load_verified_fit(root, raw_root=root)`，由其验证硬钉的发布物、八日实际 NPZ、88 个原始小时及全部 fit 权重身份。冻结清单应明确绑定这些已有研究对象，而非接受任意文件列表。已有固定源码、日历和选择规则应直接复用。
3. **stage2 绑定实际 selection。** 四个 selection 日的日期、小时及 NPZ 必须完整，与 selection 收据引用的字节身份一致；被选模型、预注册选择规则和 Runtime 协议输出身份必须匹配。仅有 stage1 文件或文本“已选好”不得放行；无法验证则在 fetch 前拒绝。
4. **解析与哈希同一快照。** 对 freeze 一次 `read_bytes()`，从该 bytes 解析并计算 SHA；校验的 artifact 也应使用同一快照或可验证的不可变文件身份。首次接触数据前记录 freeze 身份，续取只能使用相同冻结身份；失败不抹去已曝光记录。
5. **429 作用于整个请求组。** 每次真正 `urlopen` 前检查共享 stop/cooldown，包含 alternate-origin 分支。已在途请求不一定能撤回，但收到 401/403/429 后不能再派发新请求；Retry-After 应保留并约束后续恢复，而非只写入错误文本。线程池最好有界提交，避免一次排满全部小时。
6. **原子发布与可解释失败。** 原件、NPZ、阶段收据先写临时文件并完成验证，再不可覆盖地发布到正式路径。统一记录异常、完成小时和残留位置；成功收据与旧 incomplete 之间应有明确的 attempt 关系。坏临时文件不能变成“存在即缓存命中”的正式原件。

另一个应随修复闭合的具体一致性检查：decoder 重读原始小时后，`audit.hours` 中的 SHA/字节数应与 `fetch_one` 回执对应一致。目前两个来源都放入结果，但没有显式比较；stage0 有已发布输入/支付/NPZ 身份兜底，stage1/stage2 没有相同的已知字节基线。至少需对照这两个已有摘要，避免“下载回执指向一份字节、实际解码使用另一份字节”的静默错配。

## 现有 test_diagnostics 覆盖评价

现有三项收集测试分别覆盖单请求 429 不换源、已知 stage0 原件缓存变更、freeze artifact 在调用前改变。它们有价值，但没有覆盖 `run` 的阶段状态机、并发共享限流、freeze 在核验中的替换或写中断恢复。

其 `test_changed_frozen_artifact_refuses_next_stage` 先把任意 `{}` 文件当成合法冻结对象并断言接受，实际上固定了当前过宽的接口语义。修复后应改用角色正确、与真实生产门相同结构的合成对象，分别检验合法路径成功和不相关对象拒绝。没有必要为代码格式或无关结构增加测试；应把新增验证集中在上述会影响曝光顺序、身份一致性和重放恢复的分支。

## 修复后独立复验：有效数据路径实际执行

本次独立回归用时 **222.27 秒**，退出码为 0。其开始和结束的源码身份相同：

| 文件 | SHA-256 |
|---|---|
| `october/collect.py` | `9acba7154c6f5a82a4642fcb869a3c84d8bcb42844766c7177e643a314150ad9` |
| `october/stage_gate.py` | `f052c29e8f29e572436664d0b1d593b20c5f7873b7d93dcb1be17edcc18388b6` |
| `october/input_guard.py` | `65deb8982752bf9a06322a87843ed7036460fa7e812c9a0f527f280be53e2948` |
| `october/runtime_lock.json` | `86edc10becb946d9c20bd5a2a6793b5c208ee5813815b61cbef8ce13b6ad432c` |

[collector_postfix_probe.py](collector_postfix_probe.py) 提供可复用的 `SyntheticOctoberFixture`。它制造 **132 个真实 BI5 格式的合成小时**，先构造八个 fit 日，后构造四个 selection 日；没有任何 final 日期 NPZ。实际运行固定 decoder、五套 clock 的面板检查、九组 CI 数值 fit 的逐字节身份检查，以及固定 Runtime 源码和原生构建中的 **6,561 个三值策略搜索**。首次独立 8→4 smoke 也已通过，耗时 83.33 秒；该次只用于确认 fixture 能通过生产门，不替代下面的故障注入回归。

合成 fixture 只替换 `input_guard.published()` 的输入元数据及其 `ci_fit` 文件摘要，让制造的数据拥有可检验的发布基线；没有替换 decoder、CI 求解器、Runtime 身份检查、原生搜索或 native 回执重算。HTTP 始终 mock。这里的“真实执行”指实际数值程序执行，**不是实际市场数据复现**。

| 原问题 / 新增边界 | 实际到达的修复分支 | 结果 |
|---|---|---|
| 前置阶段只有空 JSON 仍可取数 | 先通过正确角色、路径、摘要及真实八日 fit，再把 stage0 收据改为空 JSON 并更新对应清单摘要 | 因 `prior stage is not complete` 拒绝；fetch 为 0；没有新 attempt |
| Freeze 解析/摘要不同快照 | 有效 freeze 完成一次真正 native fit 回执重算后，才在同一次核验中替换 freeze | 因 `freeze changed during verification` 拒绝；不是旧 fixture 的 schema 提前失败 |
| 429 后并发请求仍换源 | B 先进入 503 错误处理，A 再返回 429，随后放行 B | 两次原站请求；alternate origin 为 0；两小时都不完整；有一份持久限流记录 |
| 当前阶段成功收据检查太晚 | 使用实际完整 stage0 收据重新运行同一阶段 | 在 decoder/fetch 前拒绝，调用数均为 0；没有新 incomplete |
| 写中断污染正式缓存 | 临时原件只写 5 字节便抛出错误；随后用有效 BI5 重试；再注入截断缓存 | 正式路径和临时残件均不存在；有效重试成功；截断正式缓存被真正 decoder 拒绝 |
| 异常缺少统一收据 | 在有效 freeze 后分别注入 probe、future、阶段解码、NPZ 发布异常 | 四个分支各新增一份失败收据，绑定相同 attempt；记录缓存小时分别为 0、1、44、44，且明确这些哈希不是验证成功 |
| 跨运行持久限流 | 第一次 429 带 120 秒 Retry-After；立即用新 run/new Event 重试，再启动全新解释器检查 | 实际 mock HTTP 总共只调用一次；新运行和新解释器均拒绝提前取数 |
| 失败后的合法恢复 | 保留六份失败收据，从 44 个完整合成小时继续运行真正 `collect.run(stage=1)` | 零 HTTP 完成四日；失败记录全部保留并绑定同一 attempt；随后真实 CI choice/native veto 重算和 stage2 十二日门通过 |

回归运行方式：

```bash
python -B qualification/wsp_r21_20261214/scan_audit/collector_postfix_regression.py \
  --output qualification/wsp_r21_20261214/scan_audit/collector_postfix_results.json
```

`--root` 可指定一个**尚不存在**的私有目录，保留合成 fixture 给其他独立核验复用；默认使用临时目录并自动清理。脚本会拒绝覆盖已有 fixture，最后也会拒绝把运行中改变过的源码判为通过。已经保留的原始诊断脚本仍是旧版本的诊断复现器，应使用此新回归程序验收新接口。

其他环境使用 `--runtime-root /path/to/hepta-runtime/examples/wsp20/ternary` 指定已按 `runtime_lock.json` 构建的原生目录；当前默认路径只为本次工作区方便运行，不改变所核验的文件摘要。

### 复验范围与剩余边界

上述结果使原六项缺陷在记录的版本上闭合。随后发现最外围缺少跨进程单写入者约束：相同 attempt 身份本身不能阻止两个并行收集进程各自发起请求。实现者随后在 `run` 外层加入非阻塞 `flock`，将原异常收据包装保留为 `_run_with_evidence`，锁文件使用持久 inode、不 unlink。该并发边界已完成下方独立短测；没有把前面的单实例回归误当成锁测试，也没有重复 6,561 策略实验。

该回归没有读取真实 stage1/stage2、真实 checkpoint 或 SCAN final，没有模型收益结论，也没有新增任何云训练作业。它证明阶段门能在完整有效前置证据下工作，以及这些具体故障会被正确拒绝或记录。真实模型质量的比较仍需当前预注册、冻结身份的市场实验结果。

## 单写入者锁补丁：独立双进程复验通过

锁补丁版本的 `collect.py` SHA-256 为 `075498d194ccb1c6f4a9663e8e52bf85e8be1c7313ac6f3bbc73553b9cac43a5`；`stage_gate.py` 仍为上述 `f052c29e…`。程序和结果分别保存为 [collector_lock_probe.py](collector_lock_probe.py)、[collector_lock_results.json](collector_lock_results.json)。先在系统临时目录验证通过（2.46 秒），再针对实际工作区文件系统验证通过（**3.04 秒**，结果文件记录的是后者）。

测试使用两个独立 Python 解释器，均调用真正的 `collect.run`。持锁者只把锁内工作体换成等待释放的 sentinel；这样隔离锁的行为，无需再次运行 decoder 或 native search。已有 stage 收据的测试保留真正 `_run` 提前检查分支。

| 场景 | 实际结果 |
|---|---|
| 第一进程持锁，第二进程进入 | 第二进程在 0.125–0.262 毫秒内抛出明确占用错误；evidence、body、decoder、fetch、freeze、attempt、failure、HTTP 调用数全部为 0 |
| 第一进程正常结束 | 第二进程随后可取得锁并进入原 evidence/body；attempt 和失败文件快照不变 |
| 第一进程抛异常后结束 | 锁释放，新进程可进入；文件快照和锁 inode 保持不变 |
| 第一进程直接 `os._exit(23)` | 由内核释放锁，新进程可进入；不需要删除锁文件 |
| 已有当前阶段收据 | 真正当前阶段检查仍在 decoder/fetch 前拒绝；没有 attempt/失败记录变化；拒绝后锁已释放 |

锁文件在整个测试期间保持相同 inode；没有引用行情、权重或 final 文件，没有网络请求。运行方式：

```bash
python -B qualification/wsp_r21_20261214/scan_audit/collector_lock_probe.py \
  --output qualification/wsp_r21_20261214/scan_audit/collector_lock_results.json
```

脚本默认在当前 checkout 的文件系统内创建并清理极小的临时 fixture，可用 `--temporary-parent` 指定同机其他文件系统。它有意只验证新的外层排他约束和已有收据早拒绝语义；222.27 秒的原生全路径回归与 3.04 秒的锁定向回归分别记录版本和范围。
