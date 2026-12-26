# 组合读集 V7：最终 36 文件与 99 处差异的静态分类

结论：已核对所有最终文件身份，并为 `FINAL_VS_TESTED.diff` 的 **99 个 hunk** 建立逐处索引。除已批准的一处测试冗余 clone 删除，未发现新的逻辑修改。没有执行格式化后的 Rust 测试、HIA native 或任何模型实验。

最终包为 171,375 B、40 成员，SHA `cd3fe2d0de01b7d874b38e908e8024f08afa95771c28452c97627b21893c8348`；最终 manifest SHA `4723bffc7dcf53d636839de9d384b5e6ff7e107d52cd98399ca7ec4873295359`。对应已测 V7 manifest 为 `167e6b540a3231f76323740f7fdf4e9212e00c6ae9e4e407412fb1eb6c33eb38`。完整差异为 169,640 B、3,642 行，SHA `565f420ac0d08d2355b6097aba9843995085206f9d9757e2f4362f3778c5cb44`。

## 分类方法和边界

首先直接比较冻结源码、原 POST_FIX 快照与最终包：fix 只改变 `cell_sparse_mem_tests.rs` 的 8 个字节，其余 35 文件保持冻结字节。再比较 post-fix 到最终格式化字节：12 文件完全相同，13 文件只涉及空白/换行、尾逗号和连续 import 排序，11 文件另外涉及下表列出的表达式块排版或模块排序。

辅助分类器保留字符串、raw string 和字符字面量，单独记录注释，比较连续 import 块及终止位置逗号之外的 token 序列。它**不是 Rust parser，也不是程序等价证明**。没有把括号和花括号全部删除后宣布等价；剩余的 11 文件差异逐项读到了原表达式、调用链和模块属性。逐 hunk 的文件、原行段、两侧摘要、类别和人工说明保存在 `composite-readset-validation/FINAL_FORMAT_REVIEW_V7.json`。最初保留的未决分类在 `FINAL_FORMAT_CLASSIFICATION_V7.json`，没有覆盖它来隐藏人工复核阶段。

所有注释的内容序列保持一致。唯一字面量序列位置变化来自 `cell_journal_composite.rs` 的两组 `#[path] mod` 排序，两个路径字面量各自始终跟随原模块名；不是字符串内容被改写。

## 11 个需要明确阅读的文件

| 文件 | 实际变化和核对点 |
|---|---|
| Agentd `intelligence_canonical_cell_v3.rs` | `Single` match arm 外加单表达式块，map closure 内包围 `match` 的冗余块去除；原 complete 调用、三个参数、variant 映射与返回表达式不变，没有插入使返回值丢失的分号。 |
| `intelligence_sparse_mem_native_qualification.rs` | actual clock closure 和 `consumer | duplicate` 分支排版为表达式块；原 `.sample("stage")`、`cold_consumer(...).await`、角色、参数、deadline 均保留。 |
| `intelligence_sparse_mem_native_records.rs` | `digest_field` closure 外加表达式块；索引、`as_str`、`parse`、`expect` 链不变。 |
| `intelligence_sparse_mem_scoring_fixture.rs` | alternate confidence 赋值及 ChangedIdentity/ChangedAssignment/ChangedTemplate/WrongFeature 四分支加块；每个赋值仍是原表达式，补置信度公式、候选和负向扰动不变。 |
| `intelligence_sparse_mem_stage.rs` | template digest 的 `map_err` closure 加块；同一 Rejected failure 保持，capture/witness/scorer/clock 顺序未动。 |
| `intelligence_sparse_mem_test_support.rs` | 文件 open closure 加块；OpenOptions 的 read/write/open/expect 链不变。 |
| `intelligence_sparse_mem_use.rs` | 两个 `ok_or_else` failure closure 加块；同一 TimedOut 值保持，Instant 在 provider 前、checked 算术、budget 比较及严格 expiry 判断未动。 |
| Agentd `lib.rs` | 相邻 `intelligence_product` 与 `intelligence_sparse_mem` 模块声明及连续 public re-export 按字典序排列；模块路径不变，无 `macro_use` 属性。 |
| Neuron `cell_journal_composite.rs` | `binding` 与 `measure` 的完整 `#[path] mod` 对一起排序；路径与模块关联不变。两个模块没有 `macro_rules`/`macro_export`，没有把模块排序当作任意宏作用域等价规则。 |
| `cell_sparse_mem_bounds_tests.rs` | oversize-policy 负向案例的赋值加块；2048 项非法 policy 与拒绝断言不变。 |
| `cell_sparse_mem_tests.rs` | s-prediction/s-policy 负向赋值加块，所有被改数值和拒绝检查不变；另有下面那一处已批准 clone 删除。 |

尾逗号增加对应跨行调用、struct/enum 字段或已知断言宏的排版。单表达式 match arm 加块后，原分支分隔逗号可以省去；这类变化列在人工复核中，没有与普通尾逗号一概混为一类。

## 唯一 fix 变化与范围恢复

`cell_sparse_mem_tests.rs` 中 `let mut old_at_new_head = original_query.clone();` 改成 `let mut old_at_new_head = original_query;`。原变量在此后不再使用；测试仍只修改该 query 的共享 anchor，并断言原键与新 head 组合会被拒绝。这一变化已在独立的 `POST_FIX_CANDIDATE_VS_TESTED.diff` 保存，post-fix 原 SHA 为 `6ee7e3c08651d8e697489fc0f6da757a43bea6715447228294ac2572fe4a756e`。

scoped fix 还顺带修改了两个范围外的 baseline 文件，原 outer guard 因此 exit 1，虽然 inner fix exit 0。已分别保留两份 before/after/patch，依照 ef28 的实际 Git blob 恢复它们，再验证 36 post-fix 源、全部 support、旧 CLI 与 dirty scope。原失败没有改称成功。随后原 `just fmt` 与 `git diff --check` 各 exit 0；没有第二次 fix，也没有格式化后测试。

最终包和 JSON 索引提供给主代理继续独立发布审查。本记录不把格式化后的文件冒充为另一次实际测试输入，也不把词法分类器报告替代完整的原测试和原生证据。
