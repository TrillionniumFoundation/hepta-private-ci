# 双掩码接口：七树实际回归通过

正常任务 `1a28e34ad80-774e-8845` 已退出0，无超时、自动重试、取消或出版错误；stdout148B完整、stderr0。ROOT已完整接收13原件，共124,140B，核全SHA、长度和原manifest；两份5,056B默认Torch RNG状态逐字相同。

## 实际通过的行为

1. 旧四输入/四输出接口的数值、计数、history与序列化record保持。
2. 显式四输入/四输出数值相同，并保独立mask身份。
3. 固定合成video输入实际改变text输出字节：独立输入mask保留video条件，输出mask只限制请求文字；测试中的历史耦合路径输出y，新路径输出x。
4. 相同h0也不会丢弃不同输入可用性原字。
5. 八种非法mask在模型调用之前被拒绝。

实际7棵完整树、7 initial、532 head/emit/decode、63 policy、56 advance；初始化随机入口0。另3次fixture evaluate_tree、228 payload评分、219 terminal joint评分，目标来自fixture自身输出，用于数值等价；cohort、bank、真实checkpoint、encoder和训练均未调用。

所有计数由调用前/返回后/异常钩子实际记录，全部无raised。532 payload当时完整生成并解码，没有逐件另存，因此本归档不声称恢复了全部payload原字。

## 实际成本与范围

发布前wall18.210240783169866秒，user CPU14.654205、system0.522218，合15.176423秒，峰值RSS356,036,608B；正常外限60秒/1GiB/CPU100/nice15保持。源、plan、五定义与运行环境声明逐件前后身份一致。

这关闭了固定接口回归中的输入可用性/输出请求耦合错误。测试使用明确固定的合成参数，不提供自然样本质量、生成器训练、全模态泛化或生产owner链的结论。旧训练仍沿原coupled默认接口，本次新API另由真实单树V3验证。
