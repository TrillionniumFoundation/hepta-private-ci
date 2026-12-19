# affine-yz 实际格式后像：独立数值与断言窄审

结论：本次两个格式后像未见新增数值、错误优先级、权限或断言行为阻断。
这是实际 CI 后处理的静态补审；没有运行 Rust、AST、测试、候选、H 或 ref。

## 固定原字与范围

完整实际 patch e2309eadd622ef26528ded172af3c9f7fd78fed4（26,225 B、25 hunks）已全文读。
core 前50f1b908055209ad623d9c8eaef60e2391af949e→后1504ec8113fdb711c79f2dd6a654448e18d07fd4；
tests 前39c6ac9d77fc065cfefb39e274e54cf051b5d6f7→后6df6f0eb023c7aa87d05ca60d83fa4a977a1f288。
两后像400/424行均全文静读；前像按全部差分及已审原实现核对，五原件均正常Git取回并独算Git/SHA256。
独立纯文本正向/逆向重放9+16 hunks，均逐字得到原后/前像；未重复ZIP/manifest全档验收。

## 实际结构检查

1. core 的floor_q32欧几里得32步长除法未动；enclose的checked_add及错误传播只换行。
2. KnownAtLeftMicros匹配臂把i128::from(n)包成返回该表达式的块，没有分号、额外求值或修改duration域。
3. beta/rate/kappa/continuation/W/fee各界、mass/mean/covariance检查及其顺序保持；零物理/零tilt费用仍先拒Pending/Unknown。
4. 行记录p/w/x/ell相同；正负W选择端点的if表达式仅展开，未交换符号或下上界。
5. A/T/B、time_denominator、shift、N/D、Z及orthogonal_remainder全部运算符/操作数/次序相同；未增加取整或重结合。
6. input/profile/evidence字节构造顺序、四个未知误差None和AuthorityPosture::DENY_ALL不变。
7. tests保留全部11个原叶及fixture值。均值/协方差失败、旋转方向、±1/10、左/右费−9/10与−7/10、
   三原子残差、两层[42949672,42949674]、净值−128域/−256端点及零tilt未知fee断言均原义。
8. 多行assert_eq!仍同一个宏调用、同样左右参数；闭括号移行和可选尾逗号不改变比较对象。
9. 最后一叶仍明确比较(None,None,None,None,AuthorityPosture::DENY_ALL)，并保留history/duplicate/128/129/identity各拒绝门。

字符串字面量序列、数字字面量序列、11测试名分别纯文本核同；这些机械辅助不单独替代上述语义审阅。
未发现本次fmt增量需要源码修补或新增测试；没有把“纯格式”当作编译/执行证据。

## 实际工程证据边界

repo报告原固定source whole-NDU176通过、fix差分空，最终门false来自protected_lines按物理行比对：
DENY_ALL断言末尾原同一行“));”被展开为后续行“);”。本peer亲读原补丁/后像，确认断言本身仍在。
本peer没有独立重收该CI日志/XML/ZIP，原176事实引用repo实际接收；不把静态补审冒成全档独立验收。
保留原gate失败、postprocessed_content_tested=false与现有protected_lines；没有要求放松该门。
若ROOT应用两后像，应按新source运行原正常工程门；原176前像结果不自动覆盖后像。
