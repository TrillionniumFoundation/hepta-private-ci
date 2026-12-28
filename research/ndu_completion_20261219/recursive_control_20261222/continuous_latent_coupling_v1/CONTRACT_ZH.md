# 固定数学执行接口

源冻结并全文读回后，只允许调用 REQUEST 的唯一入口一次。旧 arithmetic/flow 库只作为数值函数使用；旧数学 fixture 入口、Rust/H/Reader/模型/owner/训练全部为 0。五组固定输入不根据结果改变。

core 先产出全部五组；independent checker 以自己的 factorial64、Mobius、Q96 向外舍入和条件平均逐段验证，不能调用 core 的 evaluator/selector/coupling helpers 或 A.flow。共两个独立 arithmetic meter；各保留原帽，合计上界为二者之和，不伪称全部原语均已计量。任何数值首错返回 complete=false，保存已返回 service flow、完成 case、checker prefix 和各 first_error。未返回的中间计算只由工作计数/停止阶段表示，不伪造返回值。

所有概率距离、L、jump、strip mass 在这五组声明数学 laws 中解析可证；真实模型没有这些数据。因此代码的 coupledBackupError 接收的是调用者另外证明的证据，不能把数值输入合法当成语义真实。缺证据应由集成层报告 BoundUnavailable；不以 0 填充。clock 菜单不一致报告 incompatible_actions，不能悄悄删动作后声称完整 optimum。

所有 selected 整数只索引记录中的 value_action_order。它们不是 MP1 native slot，也没有调用真实 owner。complete-policy/history 信息限制和累计费用口径见 THEORY_AND_SCOPE_ZH.md。Ambiguity 不提交未执行动作，但已经发生的计算费用不能退款。

实际结果会另建 immutable 包，保留本 source 包 SHA、原 fixed plan、实际 complete/first_error 与全返回 JSON。任何后继只针对明确首错作独立 diff，不重写首次失败。当前全部 actual 字段为 null，未运行入口。
