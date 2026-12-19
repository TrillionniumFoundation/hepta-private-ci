# H2 保存行独立算术复核

输入为 /tmp/hepta_ndu_20261217/Q1_H2_AFFINE_REFERENCE_RECEIVED.jsonl，2,120,332 B，SHA256 ae213454191cee12d9c08eca8e479303328e03729c2318a947ac530e8cb2c225。

4,790 行结构与32树/128 profile/4,608 generation step覆盖完整。独立Fraction逐行重算全部U和Z，重算正tilt及负W端点翻转后的Q32上下界，均全等且包含真值。

128个保存根值均在所存Q32区间内；16个八context均值由保存根值重新组合；四个train差与外包重新相减，真值及区间上界均严格小于零。HOLD eval的32个context/profile值和区间逐项相等。

零profile的32个保存根值与该行保存原E[R]相等，但行中没有完整actor counts/STOP续值，因此不冒称本次从原叶law重新展开root。这次也未codec重评分媒体、未运行reference/模型/nativeRust。

建议新增一个真正来源于保存行的Rust算术fixture：train_initial/tree0/profile3/node1/action0，beta=1、kappa=1/4、Delta=1/64，两个概率1/2和W=±1/8；直接使用所存continuation区间与right_fee=1/16。具体整数、预期U/Z/mean_net外包见RUST_ACTUAL_FIXTURE_PROPOSAL.json。

fixture只验证所声明有限条件law下的算术；identity与Measured标签不自动提供owner/费用真实性。保DENY_ALL和未知误差None，orthogonal_remainder只要求包含0，不误要求依赖区间坍缩为0。未改任何Rust源码或执行新测试。
