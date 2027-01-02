# 九根资格与执行器独立静审

结论：STATIC_QUALIFICATION_AND_WRAPPER_REVIEW_PASS。未运行资格脚本、逆根、模型或执行器。

绑定 SOURCE_FREEZE SHA256 4b4055df1c4e3f697646cb27fe92b66e14162153aa86ba934d3ac6126f3c202e，source_generation 10994071727236ddb1d0ef4636a478e01dbb3b9d8d04177e9b47a272037c5376。已完整读 qualify.py、PROTOCOL.md、SOURCE_FREEZE.json 和 execute_once.py，并独核 bundle 全12项 bytes/hash 与 generation。wrapper SHA 为 dde393e127ecc813889eb74f2b6cf4775b48c232dad47026fec6e595b9bc370f。

## 资格与复用

四数值案例为 bear/full、blackswan/full、bear/A2 cap、bear/zero cap，可行 N 分别10、10、6、1。两条实际原 query 都是 cell0，支持数10/11来自 self-exclusion 差异，不是跨cell实验。

21个train capture中，singleton cell自排除后明确unsupported；其余20×6端点=120纯有理检查。这些是借旧 PaidQuery 形状修改capture/features/cap的离线反事实代数检查，**不是120次真实owner查询**。任意downward-closed预算的结论来自定理，不来自只测六个端点。

预算cap不改变同一计划的终端law、八槽timing、费用与cleanup，因此旧R4全扫描generation值可复用。完整预算外层值亦复用；只有两个缩预算scan外层需新根。字段 original_R4_roots_reexecuted=false 仅指**旧完整扫描未重跑**；四个fast各自确实重新求所选八根及setup。

## 工作与执行边界

4×9+2=38根，38×283=10754次逆求解residual evaluation。其中fast36根/10188次，比较2根/566次。另有36次Decimal110诊断H，不新增逆根。四个mutation核objective、gain bound、tolerance、owner capability，仅验证代数，不新增H逆。所有支持/代数/读取/序列化工作计入wall time；失败部分不能冒称成功38根，协议禁止自动科学重试。

wrapper使用独占新目录、固定archive的13个精确常规成员、freeze及三个原输入前后身份/hash检查。单个自有H进程runpy一次，无subprocess/模型；检查实际512MiB硬cgroup与一CPU，并设512MiB AS及一核affinity。60秒须由实际H调用兑现，源码声明本身不算已观测。

成功包为PRE、四CASE、RESULT、STAGE、RUN_RECEIPT共8 JSON，≤4MiB，并拒绝私有绝对路径。失败留在新自有目录，不回写旧原件。

没有发现数学、复用或计数阻断。实际成功及资源执行以新收据为准；当前响应不授予owner集成资格。更早数学审阅见 [DOMINANCE_SELECTOR_MATH_REVIEW_ZH.md](DOMINANCE_SELECTOR_MATH_REVIEW_ZH.md)。

