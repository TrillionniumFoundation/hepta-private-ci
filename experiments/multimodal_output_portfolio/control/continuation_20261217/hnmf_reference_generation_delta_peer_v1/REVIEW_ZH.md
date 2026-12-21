# F52：代际边界和有效 delta 的独立静态复审

## 结论

作者原包 DEL `6fca2c15d053870a8f801ea3500b78a315f3c51e` 的两个源码目标，连同后补 gate DEL `71750d241526997c5f61df875667a66674d2cb79`，在本轮静态复审中未发现需要修改源码或阻止 ROOT 原门验证的功能问题。原 GATE 直接复用主 workspace 的完整 nextest 配置存在 standalone 准入缺口；必须使用本报告第 5 节审过的最小配置投影，不能把旧 GATE 称为已验证可运行。

这不是 Rust、fmt、Clippy、nextest 或 registry 的实际通过结论。T 没有 H、编译、项目/科学执行、Python import/AST、工作树或 ref 操作。两个冻结候选保持原字。

已完整读后像 lib `bb5d0b7b54ff3c3940ac4f99075ca3fd5926dd52`（74,051 B / 2,088 行）及新测试 `0c4c91396fe7b5c8fd5ef2f64772f1f39b1e73e0`（13,429 B / 374 行）。原像 `23573cbdd50d4357d709764de458d3e18060a1f4` 已完整 Git 获取，并由固定 commit `9b849ab60cb26677831b3fcac409317093e9585e` 的同路径再次确认。变化范围经完整补丁正反重建；不把旧文件字节运输冒称新增全仓语义信用。

作者原 33 payload 共 355,869 B，以及补充 4 payload 共 23,650 B 均完整获取并核 bytes/SHA/Git。独立文本核对 670 项，投影核对 67 项；两者都不是 Rust 测试。原 14 个 inline tests 的全文保持相等，新 sibling 声明 5 个测试。

## 1. checked successor 的传播和错误顺序

后像 1458–1462 行增加一个私有 helper，使用 u64.checked_add(1)，失败返回已有 ReferenceFabricError::ArithmeticOverflow。错误枚举、Display 和公开 API 均未改。

| 入口 | 后像行 | 保留的前置条件 |
|---|---:|---|
| ReferenceTopologyProposal::validate | 568–576 | predecessor=0 仍先短路 AuthorityBoundary，再核后继和原 flags |
| propose_plasticity | 1082–1168，1162 | self.validate、packet 身份和 signal 校验在前，返回对象中的 ? 传播后继失败 |
| apply_plasticity | 1171–1185 | predecessor 不同仍先 Conflict；同代后继失败在 clone 之前传播 |
| propose_forget | 1224–1258，1252 | missing/tombstoned event 原错误仍在前，构造 plan 时核后继 |
| apply_forget | 1261–1273 | predecessor mismatch 原先短路，同代后继失败在权限门和 clone 之前传播 |

对 g < u64::MAX，新 helper 的值与原加一相同；对 g=MAX，返回明确 Err，不产生 generation=0。原构造器、generation()、普通 validate 仍允许非零 MAX 作为最后有效快照。不能把此修复写成“最后一代不可读取”。

错误优先级必须精确表述：predecessor mismatch 或 topology 的 zero predecessor 仍先返回原错误；同一 MAX generation 若又伴有后置无效 flag，则先返回 ArithmeticOverflow。这是新的终止边界错误传播，不是所有多重无效输入错误标签完全不变。原权限条件未被取消或放宽。

生成方法持有 &self；apply 校验成功后才 clone 并修改 clone，失败不会改原快照。五处公开签名不动，只增加共享的私有 helper。

## 2. clamp 后 delta 与原 apply 相容

weight 路径后像 1113–1135 保留原 modulator、学习率、关系符号与配置最大 desired delta。1123 行 clamp 新权重后，1124 行求 i64 的 new_weight−old_weight，1132 行把它存为 delta_ppm。threshold 的 1147–1156 同理。apply 的 1196–1203、1210–1217 原严格 new−old==delta 和范围/冲突检查完全保留。

令 P=1,000,000，合法旧值 w∈[−P,P]，Π 为该区间投影。Π(w)=w，且 Π 单调、1-Lipschitz，因此 |Π(w+d)−w|≤|d|。原 desired weight delta 满足 |d|≤K≤P，故有效 delta 同样满足配置帽；以 i64 求差后转 i32 安全。threshold 的 observed 为 0 或 P，target_activity 与 homeostasis_rate 都在 [0,P]，其 desired 和有效 delta 也在 [−P,P]。P 的数值来自固定 canonical hnmf.rs 第 22 行，没有凭名称推断。

未饱和时 effective delta 与原 desired delta 相同。饱和时仅纠正提案记录，不改变最终更新目标。1125 行仍采用原条件：

    eligibility != old_eligibility || delta != 0

这里仍是 desired delta；没有改用 effective_delta。因而权重已饱和时资格轨迹更新仍保留，且“轨迹也不变、desired 非零、effective 为零”的原提案行也不会被删掉。排序、active/retired 过滤、trace decay、coactivation、authority flags 和 next.validate 都未改。

上述推导针对原正常流程产生的合法 bounded 状态，不扩充成任意手工无效 proposal 的完整验证证明；也不将此算法参考等同于当前神经/NDU 训练后端。

## 3. 新回归的精确范围

| 测试 | 静态确认的真实调用与断言 |
|---|---|
| normal_plasticity_and_forgetting_keep_exact_snapshot_successors | 2→3 plasticity、3→4 forget；完整提案/新快照比较及原快照不变 |
| final_generation_is_valid_but_has_no_successor | plasticity 和 topology 的 MAX−1→MAX 合法后继；在 MAX 对五个入口核 ArithmeticOverflow |
| saturated_weights_record_effective_deltas_and_keep_trace_updates | 五个正负近界/精确边界场景，包括资格轨迹已为 P 而 desired 非零的饱和零效果行 |
| saturated_thresholds_record_effective_deltas_for_active_and_quiet_nodes | 四个活跃/安静、近界/精确边界场景；生成后交原 apply 并比完整状态 |
| successor_checks_keep_generation_conflicts_and_authority_flags | generation mismatch、activation、forget revocation、topology zero predecessor 等普通错误分支 |

fixture 用真实 Reference 类型及原插入接口建状态；边界字段调整后显式 validate。packet 是手工合法 bounded ReferenceRecallState，测试范围是 proposal/application 层，不声称每条都经过 recall() 的全链。未新增公共测试接口、进程、网络、环境修改或旧版本溢出复现。

最后可用代的新增直接成功覆盖为 plasticity 和 topology；forget 成功覆盖为普通 3→4，MAX 的 propose/apply-forget 有直接 Err 覆盖。对应静态 helper 推导成立，但不虚构尚未单列/执行的额外测试。

## 4. 原 API、14 测试与 standalone 接线

原 #[cfg(test)] mod tests 整个尾段逐字保留，14 个原测试名/顺序不变。新 sibling 由 cfg(test)+显式 path 接入同一 lib；5 个新测试没有 ignore 或单例 cfg。新增测试路径在固定 commit 正常 NOT_FOUND，原 lib 同路径读回相符。ROOT 应继续对实际 checkout 核前像和新路径缺席，不能把固定源身份自动转成最新 main 的审计覆盖。

Cargo.toml 的 edition=2024、[lib] path=src/lib.rs、doctest=false、独立 [workspace] 已全文读。Cargo.toml/Cargo.lock 未改，直接依赖仍为 canonical cognitive-types，没有新增依赖或锁更新。本独立 crate 的 BUILD.bazel 固定路径为 NOT_FOUND，不能虚构 Bazel test target。新 cfg(test) module 的可编译性仍由 ROOT 原门确认。

根 AGENTS 全文已读；qualification、hnmf-reference、src 下级 AGENTS 固定查询均为 NOT_FOUND。sibling 组织、原 inline 不搬动、393 增/7 删共 400 changed lines、共享 helper 五处使用均符合本次最小维护范围。测试沿 standalone 原有 std assert_eq 风格，主要比较完整对象；没有为断言显示扩展 Cargo/锁依赖。

## 5. 原 GATE 的 standalone 配置补正

原 GATE b16fbc16… 使用完整 codex-rs nextest 配置。新附录 71750d24… 指出该配置含当前 standalone 缺席的 package overrides。已读项目固定 qualify.py（ba8be226…）95–113 行：既有 leaf 入口明确说明 nextest 在编译前拒绝 unmatched package filters，并删除仅指向缺席 package 的 override。本次没有实际运行旧 F52 gate，故这一静态准入缺口不是伪造的失败执行回执。

已完整审 2611 B 投影 114e7fc2df83e6c48ce98f3759cd25c2b649cc88、PROJECTION eef0d2ae… 和命令附录 1a98d43f…。独立比较证明投影全文恰为原 b4d157a… 删除所列 10 个 block；所有未删除字节相等。

删除的 package 分别是 app-server-protocol、app-server（default/local 两个）、core、windows-sandbox、hepta-learning-ledger（两个）、hepta-operations、hepta-supervisor（两个），均带原 codex- 前缀。每条 filter 都是一个正向 package(...) 与其余条件的合取；这些名称不在固定 reference Cargo.lock 的全部 24 个 package 中，亦不是其中任何名称的子串。因此这些 override 对该 standalone 测试目标不可适用；删除它们不筛掉任何实际测试。

投影保留：

- profile.default/local、继承、Junit 以及全部 test-groups 定义；
- 原默认 slow-timeout 30s×terminate-after 2、一次默认 retry；
- 全部 4 个通用 test-name overrides，包括 Windows 条件；
- 原 just test → run-nextest.py → cargo nextest --no-fail-fast 路径；
- 原 14 测试加新 5 测试，不新增 filter 或 skip。

ROOT 在自己隔离 checkout 的 .audit_tmp/f52-gate-v2/nextest.toml 放入该原字输入，使用附录命令：

    just test --manifest-path ../qualification/hnmf-reference/Cargo.toml --config-file ../.audit_tmp/f52-gate-v2/nextest.toml --locked --test-threads=4

justfile 工作目录为 codex-rs，上述两个 ../ 路径一致。该临时 gate 配置不能混入两个生产目标或作为仓库测试策略修改提交。原 .config/nextest.toml 和旧 GATE 历史均不改。所有其他 fmt/check/fix/clippy/registry 命令保持原 GATE。真实 nextest 准入、发现 19 个测试与运行仍由 ROOT 独立验证；余下配置/依赖错误必须保留，不再凭静态投影声称已通过。

formatter changed_paths 含 staged/unstaged/untracked；rust_file_command 使用目标最近 Cargo.toml 的 edition 与目录。因此新 sibling 能由原 fmt 枚举，实际 formatter/fix 后像仍需另收。原 workflow 的 reference Clippy 三个 legacy exemptions 不变。registry 继续检查原 13 个 required test token（inline 实际共 14）；新 5 个 sibling 不替代原 token，registry 字符串检查不能冒充模型或生产接线成功。

## 6. 复审记录与保留边界

完整获取的 37 payload 分成原包 33 件和 gate 附录 4 件；READSET 明确区分全文语义审阅、选定范围审阅与仅身份读取，作者的 629 项 checker 不是本作者重跑的结果。

本作者第一版纯文本补丁 parser 期待 diff header 后立即出现 ---，遇到标准 new file mode 100644 行而报“old path header”。原失败保留。第二版只对这一个新增普通测试文件增加该确切 header 识别，随后仍核 /dev/null、目标路径、所有 hunk 计数和双向全文。两个 Rust 源和 patch 完全未动；670 项正常结果只是文本身份与回拼。另 67 项投影核对只证明配置的最小删除关系，不能代替 nextest 实际结果。

公开权限常量仍全 false，README 明确本包是 algorithm qualification reference，canonical wire/authority 仍属原 cognitive-types。此修复不证明当前原始多模态 encoder、共享 θ、NDU 训练/HIA 运行链已完成。

交付为正常 immutable Git 文本，未声明本地文件已物化或 branch 已可达；没有提高全仓审计覆盖。ROOT 需从实际选定 checkout 再核两个目标前像/新路径，并保存真实 fmt/fix 后像与 check/clippy/19 测试/registry 原始结果。最新 main 观察不自动迁移固定 9b849 的覆盖。原 gate、作者元数据失败、本轮 parser 失败及所有以前的运行结果保持原件。
