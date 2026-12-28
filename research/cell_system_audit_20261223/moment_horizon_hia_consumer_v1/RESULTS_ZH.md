# H12 公开 HIA consumer：首次执行与取证结果

**冻结源修订 V2 的首次实际执行通过，随后只读原件复核也通过。** `README.md` 保留执行前冻结文本；本页和 `SUMMARY.json` 记录执行后的状态，原 16 个资格源及其 manifest 完整保存在不可变原件中。发布脚本随后经过实际格式门禁，资格态和发布态的精确差分另行记录，格式后没有重跑资格。

执行 job 为 `1a2a3443783-d253-138d5`，ROG confirmed exit 0，stderr 为空，没有重试。使用 ef784 的公开 Python direct emitter 和普通公开 HIA service，self_hosted=false；没有使用 B3，也没有修改默认 scalar 安装。两个新公开 emit 的 object/ELF 均逐字节匹配此前 H12 数值资格映像，因此保留旧 1,531 案的数值证据，没有重复运行它们。

## 实际完成

| 验收 | 实际结果 |
| --- | ---: |
| 20 代表案 × baseline/candidate | 40 原生 f0、40 Core VM |
| serial、cold reopen、worker、两种 expiry | 13 原生 f0 |
| 总原生 entry | 53 |
| acquire / 确认 release | 各 15 |
| public invoke 请求 | 18：13 返回、5 admission 拒绝 |
| host/API 拒绝 | 13 |
| 保存响应副本的拒绝诊断 | 12，0 新执行 |
| 最终活跃 lease | 0；实际 SQLite 15 行均 inactive |

13 个真实 lease 全部取回三个完整 buffer artifact，核对状态、原输入、输出和空 workspace。零质量及 Core 拒绝没有可执行 action。after_result 与 after_release 两个固定 clock 案都实际执行 f0、确认释放并拒绝交付 action；异常 observation.action=None，原 output words、数值和完整 buffer 仍保留。worker 案是串行等待结束的实际线程调用，不推导一般并发能力。

V1 静审发现了 release 延迟可跨越 deadline 的缺口，所以在任何科学执行之前保留 V1、冻结 V2，并增加一案。V2 正常返回前的最后检查位于 release、状态封存和清理之后；该检查后没有 service 调用或成功路径序列化。两版来源、精确六文件差异和修订理由均保留。

## 完整原件核对

原始包 `RAW_EVIDENCE_V2.tar.gz` 为 1,416,737 字节、687 个文件成员，SHA256：

`62da94b956566c4d07821328e44ff9579e245bffcd1fac9f3e6ef2de963d716d`

22 个固定版本的传输块及全包 hash 均通过；各成员 size/hash 与清单一致。独立 checker 不导入候选、compiler 或数值 oracle，只读取原件：81 个公开 artifact、462 个源码/引用/安装身份、40 个实际 batch 输出和 13 次完整三缓冲全部匹配。它还以只读 immutable SQLite 连接验证真实 lease 集合与 generation，数据库前后 hash 不变。复核没有调用 native/VM，也没有重新求解数值。

源码 manifest 是 `6490cd8a68ca82d505058f2f5695fc95adcf9042c7a3cb8a6b30bcf18c2ad703`；实际 RESULT SHA256 是 `8193f3ab8aabe74b69d5fce77c032bd146db743a4a75d5425ac2fc274e80b496`。证据包同时保存 V1/V2 原源码包、全部 service-state/artifact、每个 request/reply、安装信息、执行终态、原 stdout/stderr、静审与只读检查源码/结果。

## 成本口径与未闭合部分

整次资格 wall 为 15.959 秒、parent CPU 11.168 秒，子进程 user/system 分别 3.620/0.221 秒。40 个 batch ctypes 调用计时合计 146,968 ns，包含 FFI；13 次公开 invoke 方法合计 2.033 秒，包含子进程建立和 artifact 工作。几个口径覆盖的工作不同，不能用它们互相相除宣称加速，也不与其他 host 的旧时延直接比较。两臂是恒等 Core，明确结论是 **零优化收益的实际正确消费**。

公开 lease 仍没有 TTL，也没有 keyed unknown-result recovery；host 当前性门不能缩短 60 秒 native cap。adapter 的状态是内存状态，持久 request/reply 来自本片研究 RecordedService，不承诺进程崩溃自动恢复。默认 Agentd provider/scorer、真实 MEM owner commit、production admission 与 RSI 都没有由本片接通。D/E、训练、新数值 oracle 调用均为零。

## 最终格式与发布身份

Pocket4 实际 `just fmt` job `1a2a359995c-d253-13a85` confirmed exit 0；原有 326 个 dirty / untracked 路径前后身份完全一致。只有 `scripts/hepta_cells/hia_moment_horizon_consumer.py` 的排版改变，六个 Python AST 全部相同。原资格脚本 SHA256 为 `f6b3268f5e751d496dff5df5b3eff532277d2fd1fabd858204aad91bd0dab4a2`，发布脚本为 `054fdfc874653bd12f53acd81205919191a5e94f5bf55c08094828e4ebc38829`。`PUBLISHED_FORMAT.json` 和 `QUALIFIED_TO_PUBLISHED.diff` 保存完整对应关系。

第一次格式运行器在读取工具版本时发现独立 PATH 没有 Ruff，尚未执行 `just fmt` 即 exit 1；仓库实际通过 `uv run --frozen --project scripts` 使用 Ruff。原失败、原 staged 源和原资格字节均保留，修正环境记录方式后实际格式命令通过。工具为 just 1.58.0、uv 0.14.0、项目冻结 Ruff 0.15.13。research 下五个 Python 不在该仓库 formatter 的选择范围，不能据此声称它们通过 Python lint。

Root 另行核对原 687 个成员及 13 次 lease 原件，记录在 `ROOT_RECORDED_REVIEW_V2.py/json`；这属于只读证据审阅，没有再次执行数值 oracle。完整格式包另含 30 个成员，与原科学 raw 包分开保留。最终格式之后没有运行科学资格或测试。
