# 原v1失败后的有限证据恢复

## 状态

原v1是 `FAILED_PRESERVED`、exit1，不是完整成功的alias审计。失败原因是程序把原BP4约束个数误写为436条比较/981条总约束；固定SHA输入的实际数目是981条比较/1526条总约束。v1完整协议、源码staging bundle、失败结果、读取账本及监督回执都不可变保留。

v2仅修正该schema及自身身份，未改变目标、输入、cost budget、方法或候选。v2启动请求使用固定幂等key `wsp-601614-iid45-alias-v2`，但h返回timeout；对同一身份及精确输出路径的恢复查询返回Internal error。v2启动ack与完成状态均未知。不能从传输错误推断远端从未运行，也不能把它算成成功。随后共享工作区旧文件失去可见性；本目录由仍存活的工具状态恢复，两份bundle、三个v1远端文件及原constraints均逐字验证了SHA。没有因此重跑实验。

控制面恢复后的追加观察：原v1监督回执仍与保存SHA一致；v2目录与bundle均明确返回FileNotFound。随后按授权对完全相同的payload/key对账，工具返回 `pty_outcome_unknown`，唯一session为 `dpty-313a13abebcd2648c74c75fdd35f9d0953f7ab802524c9dbb08feaaf3cfa9ad7`。只读该session又返回 `ValueError: unknown terminal identity`；随后预定RESULT的单文件读取也没有取得完整文件。这些观察已追加保留，没有创建不同key的进程。v2仍不能计为完成。

## 可由v1已执行路径恢复的有限结论

原 `RESULT.json` SHA256为 `8a7df4628ebf2e9e7ce5dd8796711cd7d0f40a67a7a4ad49ae7e34573ea46dd6`。其trace明确位于 `perform` 完成alias循环后调用 `constraints` 的最后计数断言；并非在扫描中途失败。

该冻结源码先检查完整71433×49有限F64源表示、目标在匹配集合内，再对全部匹配行读取实际合法mask。每保留一条同字节H49且同mask行，才对 `current_hidden_alias_rows_compared` 加一；循环后又检查target仍在集合。失败结果记录该计数为1，并记录71433行/3500217个hidden word比较。因此可以推出：**这次源表示逐字节H49+合法mask扫描保留的alias集合仅包含 `iid_45/state23` 自身。**

这个结论来自失败日志计数与冻结控制流的组合，不冒充完整v2 RESULT。未保留下来的target hidden key与saved q_hex不能凭记忆补写。字节比较区分正负零；这里没有另外宣称已穷尽跨正负零的实数等价。当前平台H的检查只在源alias组内，未对全部当前平台H重新做全域扫描。

原BP4 `STATE_CONSTRAINTS.private.json.gz` 的89484字节已完整恢复并核对SHA256 `1e72b37d710f9e73631d7b05473ecfadd8d74e0476a8dd4521a9f857d16cfd2c`。其272 selected states中，`iid_45` 只含state53，safe为READ2；没有state23。结合上述源alias单例，目标组没有被原981条score比较直接要求采取某个动作。别的表示行的线性不等式仍可能间接约束它，不能由“未选入”推断任意局部编辑可行。

## 已有动作和值的交叉绑定

v1到达失败断言之前，已经检查目标tick3、A3=WAIT1、BP4=READ2，以及两个law的保存state value分别与此前one-step结果中的 `left_suffix_left_action` / `right_suffix_right_action` 精确相等。此前one-step RESULT SHA为 `ffbcb8b551c58bf65595bd2ec10bf4e598025a13f6b5929d8bf3dc47e22d2090`，已由父任务推Git并保存在Library。

| law | state23 的 A3 值 | state23 的 BP4 值 | BP4−A3 |
|---|---:|---:|---:|
| independent | 0.5731970581702588 | 0.1105471294942705 | −0.46264992867598836 |
| learned | 0.5721072005403814 | 0.09673563298974155 | −0.4753715675506399 |

表中是状态续接价值，不能误写成根价值。相应原A3/BP4根值为 `0.5419470581702588 / 0.0792971294942705` 和 `0.5408572005403814 / 0.06548563298974155`。精确有理数保留在原one-step结果中；这里浮点值仅便于阅读。

## 能与不能得出的判断

源表示没有发现“另一个完全同字节hidden+mask状态必须一起变更动作”的障碍。它既不证明只改state23的Q147权重解存在，也不证明其他状态不会随共享权重变化；需要另行验证所有保留不等式及实际Actor的全图质量。它更不证明root floor不可行。

这份有限恢复没有新Actor、head forward、policy DP、优化器、求解器、世界或entropy。v1实际成本为wall0.640066739秒、CPU0.597575319秒、RSS106800KiB；监督wall0.919384072秒。v2实际执行成本尚未取得回执，不能虚构为零或完成。它与冻结Q147实验保持隔离，没有用这些诊断更改Q147协议或选候选；只把原输入schema纠错同步给对照任务。

Git交付新增alias代码、协议、失败/恢复证据与说明。`fit53_saved_importer.py` 和 `saved_policy_defect_decomposition.py` 按 `REUSE_BINDINGS.json` 引用此前原样源码，不重复提交。私有证据包包含两份完整原staging bundle、原constraints文件及恢复观察。


## 父任务最终只读核对

`ROOT_ALIAS_V2_READ_CLOSEOUT.json` 追加记录：同一v2身份的预定RESULT与receipt路径仍返回根目录FileNotFound，科学状态保持 `UNRESOLVED_NO_RESULT_AVAILABLE`。不能据此推断从未执行、通过、科学失败或已终止；父任务没有新launch。
