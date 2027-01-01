# 固定 f1：核心候选、原失败恢复与有限数学资格的区别

固定 Hepta 为 f1f2880faee67f7d4d65aee897a35acc04cd9211。相对8c4完整179个变化路径：176新增、3修改、0删除；ahead22/behind0。两个根tree各56项且未截断，只有research/tools变化；codex-rs仍为443a429225a61ac637260b16b45f29b375b0b4b4。路径覆盖不等于全部正文语义审查，范围详见LATEST_F1_SOURCE_SCOPE.json。

## 1. 共享写入器和历史查询

固定共享候选f011f614ad0b60f0bea0e71ac86bfcc0fab27747七文件与历史候选efb0264b69a792a16ed1e86c64c652ae34dbe606五文件是兄弟提交，共同base为8baf4a9d8d9867770b44947a9149796a4412a8d6。采用12路径组合为唯一后续基线；它不是main已有的合并提交。历史query完整方法正文1,215B与我方候选相同，区别主要是文档和测试组织。

本轮发现并修复我方V1两处Agentd测试导入未声明pretty_assertions的问题，只改std::assert_eq。独立V1R1共享/历史两补丁分别真实通过git apply --check和apply，6+5个全文核同。这个结果只绑定那两份精确补丁，不转给上游基线、后来测试补强或typed carrier。

上游history的selected={0,2}在三个候选反转下不变，原测试不能区分正确remap与仅排序；新的窄测试稿改用非对称集合，另补返回副本独立性和512候选完整事实。+55/-1、生产0改动，四原测试保留、增加一测试。Rust formatter、编译和执行仍0。

## 2. 原STAGE2终态现在可以明确记为失败

上游恢复的是原唯一运行：exit100，942 run、928 passed、14 failed、7 skipped；不能写942通过，也不能把后续若干修复加回原结果。原stdout905B、stderr236,366B已完整保留。

12个失败被定位到测试拥有的临时父路径未canonicalize，拟议仅改fixture路径；另2个与旧外部worker不支持两个profile一致。历史环境未完整固定，不能从当前环境反推原环境。相关修订仍需各自真实工程验收。这个原9e729加34文件overlay结果不资格化之后PR8921/8922或本轮源候选。

固定来源：research/cell_system_review_20261231/STAGE2_ORIGINAL_TERMINAL_RECOVERY.json 与同名ZH报告；完整正文身份列入根来源索引。恢复原日志属于证据保管，不是新测试执行。

## 3. 上游有限h/a参考：完整结果已核，但不是自然输入校准

固定RESULT.json为466,108B，SHA256 b1be6a177c3972c4b3f2fd139ebc18591dd35523ea520b7786cfbcfb5c20dc70。本轮完整取得并核同；五份执行源/协议也逐字核同。root全文阅读posterior.py、oracle.py和协议域/计数，未冒称重新执行或全文审完runner。

原运行保存1,800次posterior、1,800次联合历史树、54次小域完整政策枚举，18,972棵政策。root只读保存值做42,326项一致性核对：固定grid覆盖、posterior/reference值和动作、根argmax/tie、reward减每次attempt费用、期望计数范围、54组结果及计数相加。它们不是新科学样本。

模型假定成功率eta已知且与隐藏标签、历史独立；h≤3/a≤4。失败消耗attempt和费用但不改变后验。两种reference共享branches/merge助手，因此不叫三个完全独立实现。h3/a4完整笛卡尔策略集合没有枚举。已报告0.815738139秒仅是原结果发布前后定义的阶段，不可转成普通Owner吞吐或训练加速。

该模型与本轮允许informative failure的另一候选不同：前者以b=P(X=1)，后者以q=P(X=0)。标签、law、费用和动作合同必须显式映射，不能按相同数值直接混用或转移资格。

## 4. 真实闭环仍需要的结果

共享writer保证同一进程内原写入所有者的组合，历史query返回经过受检恢复的历史事实；两者都不自动提供当前权限、外部ACK或下一请求采用。原sink仍将ProductionLedgerError转String，core丢弃成功receipt，wrapper/State仍可能在提交后拒绝。新typed carrier应先保留原身份和原结果，再经过原权限门；只读历史不得推进witness或重放未知请求。

真实模型质量门、校准观察律、独立效用producer、普通Cell加载/消费、当前租约、冷恢复、Credit结算和独立运营者验收继续分项开放。
