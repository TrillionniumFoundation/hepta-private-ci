# PR8937 Codespell 四文件修复：独立只读审阅

## 结论

未发现需要阻止这四个生产文件修复的门强度问题。当前改动是精确来源维护：退役两个在固定 base 与 PR head 都不存在的当前扫描条目，更新一个确实已变文档的 Git blob 和诊断行号；其余允许坐标、完整扫描、错误拒绝和来源检查保持。发现的历史扫描副本末尾多一个 LF 已另存 addendum，必须保留该取证边界，但不要求改动生产四文件或重跑原实验。

本次没有执行 checker、Codespell、29 方法或任何科学/原生程序，没有修改候选源、真实 Git ref 或 PR。实际执行仅为文件读取、JSON 比较、Git 对象字节身份核对及严格文本 hunk 重放。

## 1. 固定身份与阅读范围

固定 head：`80bcd725e6f63c47dd23ec49f16b568b643adb12`；base：`c35d156a427628d229815809c625285c86841741`。

完整读取 `candidate.patch`（10,046 B，SHA256 `2fb820735f5f72bd076430d658b89a5c844cce880c6463205dcce919dfbe5e81`）、`REPORT.md`（5,792 B）。`FINAL_SOURCES.json`（151,739 B，SHA256 `7f2ee1ed766aefcb3a13ffc152f3ae4d08aaf6d62967e7d39f00b5f78f160777`）全部四份源字节/长度/Git blob/SHA256核对通过。checker 全531行已读；两个大 JSON 的完整旧/新结构逐项比较；测试变化只涉及两个计数断言，没有把旧测试通过数当成本次新执行。

严格将所有 diff hunk 作用于 BASELINE_PAYLOAD 的相应原字节，四个输出均逐字等于 FINAL_SOURCES；不是仅检查 patch 摘要。

| 文件 | 最终 Git blob | SHA256 |
|---|---|---|
| scripts/check_codespell_evidence.py | 8041922061a411d57d6efeef127df51209cf6521 | 82b9ab62e58d4db68b1245b56f8a4b5c36317b0a3f7da6a1f5d578cc54f1a942 |
| scripts/test_codespell_evidence.py | a138d038e9818e86b2969299b72230fbfc5be4e1 | 4b89d4fb716f4241eb6db8b3d80becd435ec8d9e5f7345a700e1dc23d6dd8ef2 |
| scripts/codespell_evidence_ledger.json | 3a2c177a23d9aa3be0667ba8f1ae8209cd6f6b87 | 90ec56ca06f9d4c92a42b8771e6cd5b9b30f304626f1ab5985f4bb99014f1b57 |
| scripts/codespell_current_scan_review.json | dc2bcb005764f06a97d08c1ddca401746f0d6611 | e208498f3e66618ca5094f89a6a97d8865dd5138d1c97ed839bc3224d265e883 |

## 2. 两个 retired 路径没有获得新例外

移出的唯一路径：

- `research/ndu_portfolio_continuation_20261229/uniformization41_actual_v3/science_source/candidate/METHOD_AND_BOUNDS_V1_ZH.md`
- `research/ndu_portfolio_continuation_20261229/uniformization41_actual_v3/science_source/reference/basis/CANDIDATE_METHOD_AND_BOUNDS_V1_ZH.md`

独立遍历完整 c35 JSONL 清单，两者均不存在；SOURCE_METADATA 所保留的完整 PR changed_files 恰82条，与 PR API的82一致，也没有引入这两个路径。因此由固定 base 到固定 head 的保存差分证据支持“不存在”，另有原 exact-path 404 回执。不是删除现存源码以避过检查。

旧条目的全部 path/blob/reason/diagnostic 内容原样移入 `retired_entries`，只新增来源与原因。仍存的29条 entries 逐项完全相同；不存在新增条目或对旧坐标的扩大。原 configuration 与3个 encoding warnings 整体相同。

checker 的 `load_current_review`（159–240行）只把 configuration、entries、existing_encoding_warnings 转成实际 files/expected/warnings，从未把 retired_entries 加入接受集合。于是31/132改成29/130是移除两个无法再产生的精确预期，不是允许额外输出。若未来同路径重新出现诊断，它没有 retired 豁免，实际 Counter 会在 `verify_findings` 拒绝；未来无诊断的新文件仍按正常全仓规则扫描。

## 3. 一个文档的 blob/行号更新没有扩大匹配

唯一修改的历史 ledger entry 是 CONTROL_ARCHITECTURE_V2_ZH.md：

- blob：`19fca2fe7e490e1f214404d8c849fb681f1ee210` → `6452bea856c55a30274e5a892cb93016dac359a6`；
- line：147 → 472；
- 原 token/suggestion digest `c103e8acc9f58c867a139b990a7f2cc3a6377841783d09f8e0f28dbbdad2f1e2`、count=1、review_reason 均不变。

c35完整清单的实际 blob 与64,420 B长度对应新身份；完整PR差分没有再改此文档。旧147行与新472行的 people.bu.edu 引用逐字相同。原记录的三次定向扫描分别是65/65/0，新的历史配置诊断与原 digest相同；本次只读回其原件，没有再次扫描。

除了该 entry 和新增 provenance 对象，旧 ledger 的所有既有顶层值均相同；77路径/220诊断/16警告与独立 frozen addendum 的3路径/4诊断规则仍保留。旧完整 entry也保存在新增revision记录中。

## 4. 原拒绝门保持

全文检查与严格diff共同确认：

- `actual_blob`（135–156）仍验证普通文件、唯一stage0、index与worktree字节相同。
- `verify_files`（347–350）仍在任何扫描前核精确blob，扫描后再次核。
- `parse_output`（353–385）仍拒绝未知stdout、缺失/不一致count、非成对encoding warnings、额外/缺失warning，以及不符合0/65语义的退出。
- `verify_findings`（388–398）仍以完整 path/line/token+suggestion digest/count 的 Counter 精确相等，不允许子集、额外项或自动刷新。
- `main`（409–527）仍运行旧受审集合与当前全仓两次scan，保留 -I/-B、固定Codespell2.4.3、原配置/ignore、frozen source/manifest核对和前后源不变检查。
- SKIP、三份current configuration、ignore词、exclude-line内容、workflow权限与命令均未由四文件patch修改。
- 成功文字“original”改为“reviewed”更准确，未改变成功条件。

## 5. 必须保留的取证 addendum

本地旧扫描输入 `old_CONTROL_ARCHITECTURE_V2_ZH.md` 为12,621 B，SHA256 `33b5002b8ef67d6d45bf97014873c6bb4412db9288c46f5f23e0b7ad01169fdb`，Git blob `1f243753ee9e3ed8f79af447d2391e1d2f8b1a71`。

独立 Git fetch 原 `19fca…` 返回12,620 B、SHA256 `7f36c1a8003ffa985dd5c154b549e28d6633a09493f9de3183c1898d527abbb3`，计算 Git blob恰为19fca。只删本地副本最后一个额外 LF 即逐字命中该身份；没有其他不同。原扫描实际输入仍应记12,621 B副本，不能写成逐字原blob。

附加空行不移动147行，也不改变与新472行相等的URL/诊断；这不影响新生产pin，但需要修正“历史输入完全原字节”的表述。完整原Git fetch回执、原文、两行内容和身份已经保存 addendum blob `95462f4afbaf008760f574d19acec9976409e7aa`，15,464 B，SHA256 `25d63657dd492659fc12fff555061e4952318bdfbd89efa3c20346c72a384265`。保留所有原文件，不覆盖、不重跑。

## 6. 发布范围限制

本结论仅针对上述四文件，允许根按既定正常CAS路径继续集成。完整最终GitHub checkout的scanner仍需真实CI执行；局部29方法和定向扫描不等于全仓扫描通过。大JSON无损gzip的最终三条tree变更、全部64 Rust未变及最终父链属于根另外保全的发布验收，本审不凭计划替它们发通过结论。

本次新测试/扫描/格式化/科学/原生执行均为0；没有真实ref变更。
