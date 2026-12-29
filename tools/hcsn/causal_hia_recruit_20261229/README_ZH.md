# HIA 候选项目盘点与历史代码重复风险

**本批没有足够的独立项目启动新验证。** 在 14 个组织公开仓中，6 个此前已使用，7 个在本批核验的树内没有 .hepta，剩余 HeptaTorch 仅完成局部清点。新候选正文读取 0，新增计分 0。以下重叠试验只用旧样本。

## 准入与已审实现

固定研究分支 research/hcsn-causal-stem-20261229-439f56 的 eb0dca6297ea5b3e1c3f3d4c2f62adf36f167825，沿用 [FUTURE_ZH.md](../causal_hialex_online_20261229/FUTURE_ZH.md)。先登记两个未用过的独立公开 HIA 项目，排除旧路径、旧对象及迁移副本。每项目需要至少 12 个常规 .hepta 文件，长度 12,320 至 524,288 字节。按冻结哈希选至多 32 文件和各 16 窗，前后 8 窗分别为先导与计分。后续整窗和规范化去重要从头重放，每文件至少剩 4 个计分窗。两项目在完整和去重集均需相对全部必要对照平均改善大于 0.001 nats/byte，至少四分之三文件改善，删一均为正。主干归因另验直接规则。现有资料没有满足项目门槛，不替换主候选或登记伪留出。

对照 [role_state](../causal_role_state_20261229) 的 bridge.py、evaluate.py、stream.py、verify.py 和 [role_precision](../causal_role_precision_20261229) 的 role.hepta、role.py、replay.py、audit.py、test_role.py。两者都按文件清空，先用角色当前行预测再写入。旧 Q24 用 HIA 双状态递推，读出只使用第一状态。原流式校验抽了全局序号 0、5、18、19、50，共 21,120 步，覆盖三组。Q48 复核用原 0.1B 头缓存的真实后继九项似然，验证原生整数更新。两者均未把其他文件的文本作为当前选择器的跨窗状态。词法器和局部字典逐窗初始化。跨窗选择器传递的是各角色的专家证据，不能以代码重合推断选择器读了未来字节。

## 元数据覆盖

[历史盘点](../causal_hialex_sources_20261229) 已核 15 个默认和月末根树。六个旧项目为 Hepta、HeptaBao、HeptaKernel、Trillionnium-Chain、hepta-runtime、hepta-private-ci。查询公开仓元数据和 Git 树，所有当前阴性默认提交均与历史盘点一致。以每页 100 个分支列到末页，合并相同提交。无分支名含 hia。首轮纳入 main、分支数不足 10 的仓所有头、按名称顺序首尾及五等分索引、含 hia、HeptaKernel、HeptaTorch、HeptaBao、migrat、.hepta、bootstrap、assembler 的名称。另补含 hepta、neuron、assembly、tensor、codegen、language、instruct、opcode、interpreter、compiler 的名字及全部 hepta-glasses 头。匹配忽略大小写，Hepta 组合名允许单个连字符或下划线。相关组合规则命中 17 个名字。仅公开独立重取所需的提交标识和统计。

| 项目 | 名称 | 不同提交 | 核过提交 | 代表名称 | 核过的不同树 |
|---|---:|---:|---:|---:|---:|
| Trillionnium-World | 206 | 147 | 10 | 24 | 10 |
| trillionnium-os | 495 | 433 | 45 | 73 | 45 |
| CEX | 2 | 2 | 2 | 2 | 2 |
| trillionnium-os-desktop | 384 | 382 | 17 | 17 | 17 |
| TrillionniumGame | 302 | 266 | 11 | 12 | 11 |
| hepta-glasses | 119 | 115 | 115 | 119 | 110 |
| pipecat-rs | 9 | 9 | 9 | 9 |
| 合计 | 1517 | 1354 | 209 | 256 | 204 |

本批另有 1,145 个分支头未核树，不能推断其他树不存在 HIA。公共项目检索的 9 个查询在 TREES.json，检索结果中的 7 个组织外仓共享一个四条目的根树，均无 .hepta。检索覆盖受平台索引和权限限制。分支和组织清单均为抓取快照。

- Hepta 从 11ce24d7 到 632c7a92 仅 docs、hepta 子树变化，新增 2 份合长文件。该仓已经用于开发，同仓后续提交仍属旧项目。
- HeptaTorch 从 4c01eb76 到 ad3d86a7 有 docs、tests、tools、validation 变化。对变更子树分拆，tools/current_runtime 下有 19 个新增目录。观察到 8 份新增文件中的 4 份长度合格，其中 2 份 fixture/repository 文件与旧 tests 和 tools/current_runtime 中不同路径对象的 Git blob 完全相同。两条迁移路径见 REPORT.json。旧采样再查 16 个历史目录后共计 173 个合长路径、125 个不同 blob。另 2 个新增合长对象没有在本批旧对象中命中，其血缘和完整历史仍待核验。HeptaTorch 全树未枚举，不计完整可用项目。

TREES.json 中 verified 行依次记录分支序号、提交、根树、递归条目数、.hepta 数、分拆的一级子树数、名称数、入选依据。大响应失败时拆为一级子树，必要时继续分拆到完整返回。根树身份由 rootcheck.py 对未递归条目的模式、Git 路径顺序及原始对象标识重建，避免将接口回显的提交号当作树。七个 main 和旧 HeptaTorch 树均匹配已知树号。可在相应 Git 仓用 git rev-parse '提交^{tree}' 和 git ls-tree -r 提取相同元数据。census.py 只复核冻结表内部一致性。

## 旧 51 份的两层查重

按旧清单核对 Git 对象号及长度，共 4,564,145 字节。开发 5 份取从 0 开始的全部完整窗，转移 46 份按旧 positions 升序，各 16 窗。全体 1,413 窗，前 floor(n/2) 窗先导，余下 708 窗各预测 320 字节，共 226,560 个计分目标。开发组 340 窗，HeptaBao 112 窗，HeptaKernel 256 窗。没有执行这些程序。

| 计分窗所在组 | 整窗等于另一已取窗 | 与其他文件已取窗共享连续 64 字节 | 整窗在另一完整文件出现 | 整窗原样或规范化后在另一完整文件出现 |
|---|---:|---:|---:|---:|
| 开发 | 0 | 85 | 86 | 92 |
| HeptaBao | 0 | 8 | 4 | 5 |
| HeptaKernel | 1 | 59 | 165 | 166 |
| 合计 | 1 | 152 | 255 | 263 |

1. 对实际抽取的 385 字节窗，比较原字节和先将连续数字折成 # 再将连续空白折成单空格的 SHA256。唯一计分命中为 HeptaKernel 的 src/task_pair_syscall32_authority.hepta 和 src/task_pair_authority.hepta，各自偏移 30,800，后者是先导。计分后缀单验结果相同。任意偏移的子串检查以计分后缀的 32、64、128 字节子串去匹配其他已取整窗，同一计分位置重叠时取并集。64 字节门槛下，152 个计分窗在其他文件匹配，覆盖 24,024 个目标字节，52 窗有跨项目匹配。同文件更早已取窗与 73 窗匹配。三类统计允许重合。文件图仅表示相同字节片段的连接，不给出独立样本数。
2. 再查全部旧文件的任意位置，包括未抽中的字节。每个计分窗与其他 50 份逐份比较。FULL.json 逐条记录零起算的文件序号、窗序号、他文件序号、首个命中偏移。规范化查找使用规范化后的偏移，按整个他文件折叠，边界切入数字或空白串时需谨慎解释。HeptaBao 的 domain_json_parser.hepta 第 9、15、16 窗与开发组 json_decode.hepta 的偏移 52,419、76,919、81,906 完全相同。转移样本 169/368 整窗在其他完整文件原样出现，165 个来自 HeptaKernel。V8 字节扫描与独立 Python bytes.find 对全部位置表核对一致。

后一层衡量代码家族与模板重复，匹配位置可能从未进入模型。严格剔除有任一整窗原样或规范化匹配的文件后，旧转移余 20 份，含 HeptaBao 11 份、HeptaKernel 9 份。原 Q48 延续相对重置仍有 18 胜 2 负，文件等权改善 0.016048 nats/byte。另按 64 字节在任一其他已取窗无匹配筛选，转移余 9 份，原结果 8 胜 1 负。这里仅分组汇总旧分数，没有重新评分或重放去重子集。旧 48/51 胜负存在明显模板相关性。当前没有多项目复现、主干优势或显著性结论。更短模板、改名和重写仍可能漏检。

## 离线复核

仅需 Python 标准库。BASIS.sha256 对应研究分支中的旧文件。LEGACY.json 固定旧文件和窗口次序，PUBLISHED.json 各行为旧对象号、总窗数、Q24 和 Q48 的整窗重置减延续。OVERLAP.json 的 order_digest 按文件依次拼接 20 字节 Git 号、该文件各窗的八字节大端偏移和 32 字节窗 SHA256，再做一次 SHA256。原文、临时窗、模型和逐步似然未分发。

```sh
sha256sum -c SHA256SUMS
python -B census.py | cmp REPORT.json -
python -B -m unittest -v test_review
```

在带齐原研究模块的 tools/hcsn 下，另备旧的 51 个文件，按 Git 对象号加 .hepta 命名。仅最后两步需要这些旧文件。

```sh
sha256sum -c BASIS.sha256
python -B overlap.py "$OLD_51" --base .. | cmp OVERLAP.json -
python -B full.py "$OLD_51" | cmp SUMMARY.json -
```
