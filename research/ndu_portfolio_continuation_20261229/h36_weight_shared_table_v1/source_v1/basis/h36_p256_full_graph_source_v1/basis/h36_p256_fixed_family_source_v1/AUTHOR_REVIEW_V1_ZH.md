# H36 I/S P256 producer 作者源码审查 V1

这是作者自审及纯文本/身份记录，不是独立 peer，也不是测试通过。
作者 restart_ledger；ROOT/General 的新独审待单独结果。
本包新源/普通测试没有运行；未 AST/import/构造fixture/调用求根/模型/native/provider/修改ref。

## 源码结论及范围

1. 找到并完整读取原 M4 generic terminal tree，复用真实 Interval 类型与原 solve。
2. 原 solve 没有 reset，原全局 counter 的累计状态和原参数不改。
3. 有限 horizon1 组合只重复实际剩余时间步，不放宽旧 horizon4。
4. p=1 仍用原矩向外计算，不使用手写闭式 g 替代。
5. 原 fee/terminal 的真 ticks 和完整转换区间先过域门，旧 intersect 不能掩盖越界输入。
6. 图全2478节点与完整原service/fee/terminal通过后，才允许任何新 P256 solve。
7. 原 plan fresh decode 只读取 choice；旧 ACTION 浮点端点不进入P256。
8. 首动作逐个完整覆盖，新后缀采用显式保存路径；已经TAIL用真实slot。
9. setup/过去费用留完整原件，不重复扣；cleanup/close只在终值一次。
10. 原 OfflineContentController、JointOwner、同Work和五成员scope必须一致。
11. 当前新capture是只读，原 owner/decoder/step/ack/failure语义未改。
12. 新family不授权执行；原step仍执行原保存计划，后续dispatch接线不在本包。
13. 原 Work 87L逐字复制为新私有module，以避免旧optimizer __init__ 的无关导入。
14. nominal类身份变更显式：旧实例不自动迁移，producer不新建Work或清零预算。
15. 每次真实原调用紧前计attempt，局部返回先留Solution和全部counter，然后才走末检查。
16. 额外atomic薄层保持原 reservation/_before/invoke/_observe/check顺序，
    仅把原secondary类型名扩充为实际异常对象/traceback；原异常不变。
17. 输入、已完成calls、完整provisional与末次失败都保留在caller trace。
18. 200000原inverse reserve保留；64为原树外层，256为新counter/record薄层。
    费用/终值转换、路径验证、原件编码、source/owner/完整plan等有独立逻辑项目。
19. 全family上界70126082新逻辑reserve，原Work上限100M；旧caller支出不退。
20. 成功bytes总上界8126464<8MiB、23件<24；不同Python对象/RSS/DB存储不混为一谈。
21. 顶层step上界5184<5200；单路径最多36 calls，whole family最多180原calls。
22. 失败原始异常对象可能来自caller或旧owner；没有宣称任意外部异常文本都在成功bytes帽内。
23. Source文件双读/stat和owner前后比较是限定单线程身份观察，不是对恶意同UID的原子执行证明。
24. 自然未来律、共享四模态语义、stochastic failure/actor可观察性、完整策略最优、host净收益仍未知。
25. 公开历史JSON不含完整private tensor；缺失原outbox/target不能以新decode替代。
26. 新源码不暗换最新 leased Stem/ClockOrgan；仍是原H36 JointForward及旧已冻结模型。
27. 新7ordinary只是直接数值/partial接口，不等同真实I/S capture或实际全family执行。
28. 生成source generation和byte/SHA仅用纯JSON/UTF8/SHA metadata；没有把源码作为Python执行。
29. I/S58全部58原件完整保留；新增source11、旧数值6、两fork before原文均可独立取回。
30. ADD_ONLY_PATCH 11个模块/测试组可从空文件逐字重建；VERSIONED_FORK仅作版本差分，
    不是要求把旧两个公开文件就地替换。

## 已做的作者元数据动作

生产11各自Git创建/逐字读回；SOURCE_ONLY小包也逐字读回。
10个production source生成身份独立按固定顺序/canonical JSON算得
dbcb42e46f6e1e75eec89462f569a5c889fa6190f5245c8ba259849ebb179567。
旧58嵌入正文与原packet各字段bytes/SHA/lines匹配。
两fork差分为selection 6删6增、observer 5删8增；完整before/after精确重建。
旧Work、M4/tree的原文直接作为依赖，不自称新独审这些作者先前工作。
7普通方法计划12 enclose、3正常返回9拒绝；
旧public solve计划8、backup/inverse9、risk_point/probability_terms18。
上述计数是静态计划，actual全部0。

## 未完成的实际义务

ROOT/General新peer、Runtime普通7精确布局与唯一执行仍待进行。
真实I/S质量历史原件是否仍可读取，以及新READY replay owner/plan是否已实际建立，
必须由Runtime在既有授权下从原收据绑定；本包没有生成该状态。
原私有ROG UNKNOWN历史不改，不推定无副作用，不自行重试或新key。
本包没有新的provider任务、反复实验、调度续研或后台守护机制。
