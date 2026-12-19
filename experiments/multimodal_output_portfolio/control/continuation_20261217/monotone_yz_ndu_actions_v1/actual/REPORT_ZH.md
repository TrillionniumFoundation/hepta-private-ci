# 单调非线性Y/Z：完整NDU工程门实际结果

正常run [50550082816](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50550082816)、job155977007081，在事件37c88bda64ea5dc626319b04a66fd0c7a13462fb上成功完成；实际被测源码f7d7d2317c8745c24d57e3c294e0e71ae20f0935，tree59714cdba9199c303b104b8b0e6c3c04774e9b47，format/history base为fe66932432d7967e2e50e3b19487f3f2a215a502。

## 实际测试

完整原JUnit含186个成功testcase：NDU库180、ndu-modality-portfolio二进制6。JUnit声明和逐行解析均为0failure/0error/0skipped。47个必需leaf逐项恰好一次且成功，含原38及新增非线性9项；数量来自实际原件。

just test --locked -p codex-hepta-ndu实际exit0，含构建wall47.88876390457153s；scoped fix exit0/wall17.36201810836792s；fmt exit0/wall0.2148299217224121s。test后源干净且76针不变，fix无修改；fmt改变两文件8个hunk，lib及其它源码不变。三文件在五快照的保护行比较均为true。

ROOT全文审阅8个hunk：core只合并profile_digest赋值换行；tests为排版及一个数组尾逗号。无断言值、边界、authority或测试选择改变。patch按行号/上下文完整正向应用，再反向恢复原字，407项文本/身份比较通过；正常Git当前dbc6afd4前像原字也核同。后像bytes/SHA同时吻合after_fmt及final快照，随本次提交应用。

后像core f9d10d723ffdb29c597144fb7dd410d9edad1923（8842B）；tests dc3e44e431ce06fe01ec5efc13e1a454fcc5c183（14073B）。186项绑定fmt前f7d7源码。按既定规则未在fix/fmt后重跑测试，postprocessed_content_tested=false保持。

## 原件与边界

正常日志五原件492,878B、62块全部收齐：receipt296643B、manifest146582B、JUnit35807B、两份patch各6923B。各块offset/length/SHA、全件SHA、首尾及manifest四业务绑定均核同；两patch原字相同。

原manifest列626件、8,795,580B。正常artifact为2,286,377B，SHA2563691a6f3d3257eeccc303f905ddeb04e17ba7be1bd4c1fe5ab46aa2d1f8a1db0，完整633成员展开8,951,673B。恢复后的本地正常执行通道已逐件读取全部ZIP成员、核CRC及626项bytes/SHA256/Git身份；76源针×5快照、50条实际命令、47个必需JUnit叶、7个外层文件、原日志62块以及两文件8hunk完整正反恢复均通过，共3,411项保存数据检查。完整原ZIP随本次提交保存为[ORIGINALS.zip](ORIGINALS.zip)，逐项结果见[FULL_ARTIFACT_AUDIT.json](FULL_ARTIFACT_AUDIT.json)，核验程序为[validate_saved_gate.py](validate_saved_gate.py)。本地核验未运行原源码、工程测试或科学搜索。

本门实测有限单步的有符号根、ulp外包、gamma0边界、极限系数、joint Z/正交余项、二层递推、参数拒绝、未知费用和identity。shadow仍有四类误差None和DENY_ALL；尚未接入默认owner或改变当前CE训练。本结果不等于一般连续BSDE或共享权重全局最优。
