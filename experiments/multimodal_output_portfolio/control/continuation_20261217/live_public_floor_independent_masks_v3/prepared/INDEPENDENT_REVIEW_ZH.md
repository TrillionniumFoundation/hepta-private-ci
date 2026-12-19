# 独立双掩码 live-tree exporter V3：窄增量 peer
最终包 5fd3c15f0c973215a9c7e495541a9fa33d391822；runner fad9010a8f11fae74cd6703eaed5a9e4861cfe3f（348行 / 18,981 B）。
结论：本次明确修复 binding_facts 的 tuple 根因；在已读三源码、双掩码接线、固定请求和资源范围内未发现剩余静态阻断。此结论不是实际运行通过。

## 实际失败与旧审阅更正
ROOT 报告旧 V2 job1a28e26f7f0-774e-87b9 exit2，尚未构 live tree，错误为 binding_facts 字典后多余逗号使赋值成为 singleton tuple，后续字符串索引 TypeError。该 Python 赋值语义从原源可直接确认；本轮没有重新取得实际 H 日志，实际终态/10结构例通过仅按 ROOT 原件报告引用。
V1 a3780c32402d489ab505a8d38f8395469967c7e8 同样保有该逗号。我先前 peer8056dcca7e6531b1b99fac19aa6839c0471db298 漏报此处，故其“无静态阻断”在此故障点撤回；原 peer 与未执行 V1 均保留，不把 V1 写成实测失败。
V3 不重用 V2 输出。旧失败、已耗费用与未运行 live-tree 事实不能被 V3 准备身份或以后成功覆盖。

## 本轮完整阅读及精确差分
完整读 core59cc55aba378042c3fce01d96bf3c405faee2f49（269行）、runner fad901（348）、fixtures bee26440de8e700c2bacb6e3923f3974cea115f5（123），及最终合同/PLAN/PROCESS/closure/capacity/CREATE/根因说明。
V1→V2 的 core5、runner16、fixtures3 处唯一替换独立正反重放原字一致；V2→V3 的5处亦正反一致。后者只有三执行schema、删除一尾逗号、加入三行 exact dict/keys/value-dict 门。
guard 位于所有 binding_facts[name] 访问前，要求恰 generator/objective/history 三键和三个 dict 值。它不更改内容散列、目标或模型；export_live 原本正确返回 (raw,witness)，生产一处与 accepted fixture 一处二项解包，rejected fixture 只查拒绝，不能把根因归到 exporter 返回。
V3 unchanged 集合与 cd472 双mask树、35475严格floor、51e8模型、1e6codec、c6ebworker、e51区间逐字身份核同。旧双mask科学/真实测试语义继承fab192；本次不运行另一个七树wrapper。

## 实际双掩码与公开历史
初值使用bank真实 available1111；policy/advance/menu/completion使用固定 requested1000。h0、available、requested 三段完整F32原字共149B长度framing，沿途只加入所选action和完整rawbytes，不加入innovation/context ID/target。
先调用target-free build_tree_with_masks，再对已经完整生成的树评分。隐创新仍只经真实字节影响actor压缩反馈；完整raw-byte oracle的信息域更大，不能把其最优策略自动说成共享NN可实现。
exporter核76payload/9actor/73canonical/8first-branch、每件原字SHA和双mask字。相同完整history强核state/policy/count/menu/completion一致，不能只凭摘要合并。
合法根STOP、一次refine后STOP、二次refine的原actor概率分别为 k4/16、ka*ell4/512、ka*ellb/1024。forest保全部合法分支与失败质量，所有未入forest的canonical叶须原count=0并仍在witness；总count1024不归一掉失败。
目标仍为 sum(q)/8+min(q)/2 减原费用，未完成R=-1、Q32、eta1、text κ1/4均未改。旧coupled-mask零文本结论不迁移到新的四输入初值。

## 来源、请求与容量
PLAN187c35b39cb715a5b6c77ab6cec400f6062e6b7c、PROCESS319b8977a25a5321d79ee4e82f3442d8dab98f7a固定新v3独占路径；相对V2仅版本/路径/新source与PLAN身份，query、checkpoint、bank和全部资源不变。
旧实际manifest f26844 的完整现成Git原字/初始checkpoint+layout两tuple已独核。六CREATE base64逐字对应新文件且expected_version=absent、只有四个支持字段；共80,977B。十源170,247B，显式完整readset13,364,831B<16MiB；不冒称已经核新H磁盘或完整第三方安装。
单实例N≤10/E≤9/A≤6/公共组≤3，正count策略≤3375，每策略evaluate≤234，枚举主体≤789750；编译、fixtures、exp/log仍共享原2M/45秒，不保证必完成。
60秒/1GiB/CPU100/nice15、cooperative50、alarm55、CPU≤50/51、原4MiB/4096policy门均保持。正常7文件cap合3,489,792B<4MiB；raw76上界910,005B、witness保守2,053,631B<2MiB，超限拒绝不截原字。
失败保已写prefix及原异常/另列出版异常。core到deadline才返回unknown时，ordinary floor_result写门可能已经截止，不能保证该完整报告落盘；最终成本仅出版前采样。末manifest有独立回读，但必须合正常终态/stdout验收，不凭已写passed字段。
59项独立纯文本/身份/有限容量检查全通过；0 AST/import/模型/solver/H/ref。正常V3执行与原件接收只由ROOT继续。
