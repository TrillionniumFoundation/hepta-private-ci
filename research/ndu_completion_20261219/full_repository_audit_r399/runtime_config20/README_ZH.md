# Canonical runtime config 20：完整源码审阅

固定 canonical：85f378d4738b655294ff3b31647a2817ba87232c。
本批20件共464352字节、12439行，原件、20份语义笔记与连续EOF范围全保留。当前固定 main dd52ca88ae20d740c6ea8e1f6b38b16fd9d67fef 的20份完整读取逐字同原件，原工具响应另附；不等同当前仓全量覆盖。

## 计数与父子链

根正式基数2066/3898、剩1832。父完整清单942bd5ca69f1298a1b94654fcd017664b7fd1962，314724字节/a303e45f34536be7bbbb7718c88edf837f52f5d784a5ed4914858f68e3d048a1；本批按所有字段、原序删除20条，拟剩1812完整清单2fea52736dc16e4ce92a2ffbb574a9d29f4a40d0，311704字节/c99fe163029abdc5545ac41bf57e75a67e639f7d5beef99cae0cd7ed7037a714。根接受前不将拟2086计为正式。完整大父/子数组引用独立immutable blob，不在包内复制。

## 实质结论

1. MCP serializer省略Some(empty) enabled_tools；真实CLI add/remove重写所有保留server，重载后从拒绝全部变为未设置allowlist。类型、实际connection view、listing及call_tool过滤链均相接。是可达源码反例，尚无Rust实际或用户损害观测。最小修复/真实binary回归将独立封存。
2. 原ModelInfo 90%自动压缩上限有i64乘9中间溢出；配置/模型catalog可接入极端signed值。默认272000max会阻止部分大正数案例，负MIN与无max catalog另计；TurnContext饱和乘法不是相同缺陷。保原行为的安全整数计算待独立源修。
3. disabled role层、base/profile precedence与managed deny-read猜测均被实际调用源反证关闭。此前skills写目标P2包独立，不把继承false当已修。

## 范围

8件支持/规则原件和既有26包的重复支持均0新增信用，connection_manager仅明确范围。配置token/预算不是净终值、已付费用或模型训练证据。0AST、0Rust、0H、0模型、0CI、0普通ref修改；元数据SHA、差集和完整字节检查不算功能测试。

根节点已完成独立 275 项来源与账本接合，接受固定基线 2086/3898，剩 1812。新缺陷修复的 Rust 验证仍未运行。
