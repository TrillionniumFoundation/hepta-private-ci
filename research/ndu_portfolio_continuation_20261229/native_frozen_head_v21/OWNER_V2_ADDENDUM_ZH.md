# Native-head owner v2：失败原件和最终回执

状态 SOURCE_ONLY_UNEXECUTED；本次没有 AST、编译、native、NDU计算、integer root、训练或 provider 执行。原v1完整包 a96a81b8dbc8d072940fb431f822449d47b2c53b 保持不改。

## 修正

run_head.py 在执行前分别观察固定 fixtures、binary、build receipt、SOURCE_PINS及其全部源成员。真正的 finally 对每个目标、所有已封输出及两个 capture 的全部流逐项再次观察；读不到、身份不符和未封的部分输出均独立记录，不在第一个错误处停止。主失败保留 type/message/完整 traceback；完整性错误另列，不覆盖主失败。

write_bytes 将普通 artifact 配额固定为11MiB，给最终 RESULT.json 预留1MiB；总量仍12MiB，单普通文件仍4MiB。固定capture每阶段前另留256KiB，其输入/输出word数量固定，正常源码下输出远小于该上限。最终回执使用自己的预留预算，不因普通数据预算耗尽而复用同一失败门。最终 inventory 的读错误也以结构化状态保留。

这保证正常可写文件系统、owner仍能执行finally时的失败保存路径。机器强制终止或文件系统完全不可写仍需外层真实owner回执；源码不宣称能越过这些物理条件。

capture 合同新增 successful_forward_calls=6 与 failed_partial_ticks_unknown=false 的严格接合。保存负例从14增至16：新增N15成功计数矛盾、N16部分工作未知。二者都只操作已保存记录，不增加native/law/root调用。

## 未改变

数学目标仍是明确的 identity-h、固定人工payoff、六输入mean-conditional目标；并非完整implicit-h递归目标。共享trained_raw、重复输入、所有权重、step1/128、90维位算序、梯度区间、实际Delta、cfeat与17/64端点桥均不变。native完整菜单仍12 forwards/704ticks，有限law24（6含一阶）、integer bracket24，唯一head更新1。

原 THEOREM_ZH.md 的 H14 描述v1的14项拒绝；本v2 HEAD_MENU.json 与本补充将当前拒绝数明确增至16，解析证明不改。实现和README指向当前v2；原v1所有字节及未知执行状态保留。

## 尚待的正常检查

全文源审阅之后仍需正常AST/构建/owner失败路径检查和一次实际科学资格。当前仅完成源码及数学审阅，不能将该清单当成检查已通过。新输出source pins及schema与v1区别保存；不得回填旧包。
