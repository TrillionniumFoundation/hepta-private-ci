# F52：HNMF 参考实现的代际边界与有效 delta

## 交付结论

本包只改 `qualification/hnmf-reference/src/lib.rs`，另加独立的 `generation_delta_tests.rs`。两件源码仍是待 ROOT 实际原门验证的候选；本代理没有编译、格式化、Clippy、测试、模型、H 或 ref 操作。原 14 个 inline 测试逐字保留，新文件声明 5 个测试函数。全文补丁新增 393 行、删除 7 行，其中 374 行是新测试；公开 API、Cargo 与锁文件均不变。

固定前像来自 commit `9b849ab60cb26677831b3fcac409317093e9585e`，不是对 live main 的自动转移。原源码 Git `23573cbdd50d4357d709764de458d3e18060a1f4`，新源码 Git `bb5d0b7b54ff3c3940ac4f99075ca3fd5926dd52`；新增测试 Git `0c4c91396fe7b5c8fd5ef2f64772f1f39b1e73e0`。完整目标和字节/SHA 在 TARGETS.json，所有新文本均正常 create_blob 后完整 fetch 相等。

## F52-01：最后一代可读，但没有下一代

原构造器接受任意非零 u64 generation（原 669–685 行）。拓扑验证 569–576 行，以及 plasticity 的生成/应用 1158–1178 行、forget 的生成/应用 1247–1264 行，都直接使用加一。最小变更是私有 `checked_next_generation`：调用 `checked_add(1)`，没有可表示后继时返回原有 `ReferenceFabricError::ArithmeticOverflow`，不增加错误枚举或授权能力。

五处调用位置和短路顺序保留。拓扑 predecessor=0 仍先返回 AuthorityBoundary；apply 中 predecessor 不匹配仍先返回原 Conflict；普通后继不匹配和各 authority 标志仍按原分支处理。generation=MAX 的读取、验证和从 MAX−1 到 MAX 的正常提交仍有效。需要从 MAX 再生成或校验后继时，结果成为明确 Err。

生成方法持有 `&self`；应用方法只有在后继检查与原权限标志通过后才 clone，再修改 clone。新检查没有把任何修改移到失败校验之前。已有错误消息文本也不改，包括 ArithmeticOverflow 的原 Display 文本。

## F52-02：提案必须记录最终会应用的变化量

原 weight 路径先将 desired delta 限制到配置最大值，再将新权重裁剪到 [−PPM, PPM]，却把裁剪前的 desired delta 写进提案（原 1118–1133 行）。threshold 同样在裁剪之后仍写入原 delta（1146–1154 行）。应用端原有严格等式 `new − old == delta` 保持不变，故正常的近边界更新会使自生成提案与自身应用合同不一致。

本包在每个 clamp 后计算 i64 的 `effective_delta = new − old`，只把这个值写入对应 delta 字段。学习率、调制器、资格轨迹、最大 desired delta、排序、active/retired 过滤及 apply 校验都保持。weight 是否产生一行仍用原条件“资格轨迹改变或 desired delta 非零”，因此饱和时 effective delta=0 的轨迹更新不会丢失；原本会产生的饱和零效果行也不会悄然消失。

对合法旧权重 w，区间投影 P 满足 P(w)=w，因此 |P(w+d)−w|≤|d|。原 desired delta 的配置上界继续约束有效 delta。合法端点都在 [−PPM, PPM]，差值在 i64 中求出且范围可放入 i32；未放松现有 apply 的差值或新快照 validate。未饱和时 effective delta 与原 delta 完全相同。

## 新正常回归的精确范围

1. 普通 2→3 plasticity、3→4 forget：比较完整提案、完整新快照，并核原快照不变。未饱和权重 400000→450000，阈值 100000→118000。
2. MAX−1→MAX 正常有效，再对五个后继入口核 typed ArithmeticOverflow 和原状态不变。只执行将来的修复候选，不运行旧实现溢出行为。
3. 五个合法权重场景：正负近界饱和、正负精确边界的 trace 更新、已有 trace 且 desired delta 非零的饱和零效果行。均将自身提案交回 apply 并比较完整状态。
4. 四个合法阈值场景：活跃节点向上饱和、安静节点向下饱和，以及两个精确边界的零有效变化；均核自身提案可应用。
5. 普通错误合同：generation mismatch、production activation 标志、forget revocation 要求、topology 零 predecessor 和 activation 标志，错误类型与旧状态保持。

这些是 reference 数值与快照正常生命周期回归，不是网络、权限、攻击或旧故障复现。fixture 使用原类型和 crate 内私有字段构造合法 bounded 状态，调用前 validate；没有新增公共测试 API。新测试沿本 standalone crate 已有 std assert_eq/expect 惯例，未为诊断断言引入新依赖。根 AGENTS 的独立 sibling 文件约定已落实；原 inline 测试不迁移。

## 原门与接线

Cargo.toml（`c7154a0846379d29c5ddcd4d2818bc51475e693f`）声明 standalone [workspace]、edition 2024、lib doctest=false、唯一 path 依赖为 canonical cognitive-types。本包没有依赖或锁变化；固定全树不存在此参考 crate 的 BUILD.bazel，新测试由 lib 的 cfg(test)+显式 path 编译。

根 AGENTS（`faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`）要求 just fmt 与 just test。原 workflow 仍含 cargo test 历史字符串，并被 scripts/hepta-hnmf.py 的 registry 检查引用；本包不改这些原件，也不据此绕过当前 just test 要求。GATE.json 给出从 repo root 调 just 的精确 manifest 相对路径，并显式使用原 codex-rs nextest 配置以保留 local profile、默认重试和 deadline。

## 与主目标的边界

原库开头与 README 均明确这是 algorithm qualification reference，productionAuthority/current-run mutation/online topology/external effects 全为 false。scripts/hepta-hnmf.py 的验证是 closed-world registry/source-token 合同，不能据其状态名声称生产模型已接通。本修复解决参考生成/应用的一致性，不建立原始多模态 encoder→当前 Python 初值→递归 NDU→共享数值权重→Hepta cell 的新调用链，也不把 PPM plasticity 等同于当前四输出模型的全参数训练。

## 验证状态与原始失败

仅执行了本包自己的纯文本元数据核验。第一版 checker 对补丁段使用 trimEnd，误删末尾的空白上下文记录，报 old hunk count；原源码、原失败回执及输入完整保留。第二版只改该解析器为去掉一个终止换行，保留空白上下文，629 项检查通过：输入身份、精确替换正反、补丁正反、公开声明、原测试和权限常量等。源码及测试候选从未因该元数据失败变更。629 项不是 Rust 或科学测试。

本包不增加全仓审计计数；正式仍为 ROOT 已接受的 B36 1793 / DD25 snapshot 1795，B53 候选覆盖另存，不在这里提升。所有本地文件状态为未写入；完整交付以正常 immutable Git 文本为准。
