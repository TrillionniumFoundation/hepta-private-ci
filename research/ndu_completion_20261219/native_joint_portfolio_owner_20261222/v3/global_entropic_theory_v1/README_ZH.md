# Native V3 全局 entropic 理论与接口交付

来源固定为 ca4bf923d0be4ce3679f4a067134b1d0a81513c3。
四个ROG主文件与GitHub该提交逐字节相等；另三个依赖也从同一提交读取，完整内容与身份保留。

## 主要结论

- 当前MP1完成动作图最多三层：两次refine与一次paid Emit；全局求解可用有限无环后向归纳。
- 冻结续值若是同一问题的Bellman解且所选动作真实argmax，可以得到固定eta的全局entropic最优政策。
- 当前接口只接收有限冻结续值；现有fixture本身展示该冻结目标并非其真实全局Bellman解。
- 无折扣backup只有1-Lipschitz保证；残差按有限路径累加，没有代码外的gamma收缩。
- 联合law误差有局部CE界及整路径TV耦合界，两种累计方法不能重复计数。
- 1e-12比较阈值、F64误差、总体law误差和计算/后端未完成风险均必须有独立证书。
- 一般recursive NDU、共享参数训练和全局平均quality/pixel约束仍须额外状态与政策类条件。

THEORY_GLOBAL_ENTROPIC_ZH.md含215行证明、代码引用与反例。
INTERFACE_CONTRACT.json为明确标记“尚未实现”的八类接线契约，给出字段、验证规则与当前已有/缺失项。
SOURCE_READBACK.json保存七个完整已读源文件；没有写改其原Rust位置。

## 实际验证与范围

预先固定的九项有限代数检查全部通过，全部结果与每项费用保留。
计时含源字节复核和结果写入：wall2589012 ns、process CPU1598179 ns、max RSS21144 KiB。
代数H job 1a2a507076f-d253-16478：实际exit 0，stdout479 B、stderr0 B、双EOF，终态发布确认。
新Rust测试0、模型0、backend调用0、NPZ/USPS读取0；原四个ROG源码前后未变。
这些有限检查没有给当前F64 exp/log实现添加未经证明的误差界，也没有给经验law添加总体准确性保证。
