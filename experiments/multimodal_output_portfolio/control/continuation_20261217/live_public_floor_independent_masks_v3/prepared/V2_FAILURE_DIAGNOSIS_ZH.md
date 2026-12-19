# V2 binding_facts 失败：根因及 V3 最小修复

固定失败源：e2d61bf994ad3bc1c7f8fe76e1c35b3d3335d675（18,713 B）。ROOT 报告原 job1a28e26f7f0-774e-87b9 正常 exit2、未 timeout；10 个结构 fixture 已过，但没有 live tree 调用。三个实际业务原件由 ROOT 正常接收保存；本审阅尚未收到它们的 Git 针，因而不冒领独立重收。

binding_facts 的外层右花括号后有一个逗号。赋值因此产生单元素 tuple，接着用 generator/objective/history 字符串访问 tuple 时报错。删除该逗号使其成为原意的三项字典；新 exact-dict/keys/value-dict 门位于所有字符串键访问之前。这一门只验证元数据形状，没有改变 binding 内容、digest 算法或科学计算。

V3 source fad9010a8f11fae74cd6703eaed5a9e4861cfe3f（18,981 B）相对 V2 仅五个唯一替换：三个执行 schema、一个逗号删除、三行类型/键/值 guard。所有其他源全文保持原字。精确反替换恢复 V2；没有运行 Python、AST、import、模型或工具 H。

接口全调用点：core export_live(tree,binding,floors) 自身核五字段字典，返回 raw,witness 两项；生产 runner 一处二项解包；结构 fixture accepted 一处二项解包、rejected 一处弃返回只验拒绝。三处调用正确，失败发生在它们之前。binding_facts 不是 exporter 的返回值。

补做的纯文本扫描覆盖 V1/V2/V3 runner、原 core、结构 fixtures、独立 mask tree/tests 与独立 mask runner 共8件，41处字典开头。只有保留的旧 V1/V2 binding_facts 结束逗号是该赋值问题；三个 actual_shape 的逗号是 result.update 关键字参数分隔，原样保留。该有限文本检查不是全 Python 语法证明，也不把其他未读仓库接口称全部通过。

源级更正与新版本输出独立；正常科学仍为一个 P06_02 train context / fixed initial / available1111-requested1000 的 H2 树，60秒/1GiB/CPU100、4MiB floor input/4096 policies/2M work 原字。新输入增加268 B仅来自 runner文本，仍13,364,831 B<16MiB。实际新 wall/RSS/结果均待 ROOT 正常执行。
