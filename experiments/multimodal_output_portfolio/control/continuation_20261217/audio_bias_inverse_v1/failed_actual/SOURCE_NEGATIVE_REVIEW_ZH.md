# 原 head2_b inverse worker：静态补审与实际接口缺陷记录

## 结论与时间

原 source 7fe646452363a4ba4cc6828d836d6ba19ef671be 不能据本审阅标为完整可执行通过。ROOT 先独立全文审后正常启动 job1a290260670-774e-9c4d；本审阅与该作业并行。ROOT 后报 failed/exit1，首错误在 worker753。审阅者此前已读938行并口头称“暂未发现阻断”，但漏核 CE endpoint 的实际对象结构；该结论撤回，遗漏留存。本次没有执行候选、AST、模型、H 或 ref，尚未独立接收实际失败回执与完整prefix。

## 确定接口缺陷

固定 interval e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40 的 rational_record/pair_record 明确产出 lower/upper={numerator,denominator}。固定 T ae8ae423f7811f6b896e9da2039fe07a426b9b0f 第21–22行 rational(record)按这两个字段取整数。
worker753/754及820/821却作 F(*map(int, endpoint))，对字典会遍历字段名并触发 int('numerator')，而非读取有理端点。第一处在core返回、candidate完整checkpoint与fresh16树写出之后，method_invariants写出之前；另一处属于尚未到达的dev差分计算。原T.improvement用自己的正确解析器，数学上的严格门本身未因这两处转换而改变。质量/费用/底线等其他字段仍为[num,den]数组，不得一律替换解析规则。

## 已独审的算法范围

全文读938行、30行冻结合同、请求/输入，并重读实际M281650 loader/head/advance、T memory路由/评分/严格门、W974818六helper和core88841接口。确认152发生的h是head创新之前的16个F32词，sigma按原76次发射顺序；原模型类/完整accepted95899/functional6d982绑定，helper不执行旧main/run/propose。core只调用一次，无BP/encoder/新菜单扫描；完整checkpoint仅head2_b区间可变，原box保留，无R8。

缩幅之后确以fresh原字152音频重新算SSE，完整pair正gain相加，不继承selector原D_min；完整h/p/count及非audio字段需同，音频raw/history可以变。候选自己的同一count/chance law用于32有理底线与原CE strict，另要求非空真实权重编辑和全方法不变性。旧strict-all-B仍另记false。HOLD保旧完整类/路由/权重；11个指定dev正文及model-facing dev读取在decision之后，既有parent中历史dev摘要不被宣称不可见。

## 原资源与恢复边界

正常600s/1GiB/CPU100，inverse共同START+480wall/CPU400、work576/CPU480、590alarm，85文件cap合77,931,364B；native调用可越过合作检查，失败prefix不等于完成。core最多57,152正常返回head、fresh24树另1,824；进入与返回计数分列，不能把返回表缺失的异常前缀称全记录。
ROOT报告core已正常返回5,472head且baseline/candidate16树与1,216媒体已保存；此处仅引用ROOT观察。恢复应先完整SHA绑定原core返回表、两个checkpoint/layout、16树/bundle、严格输入/report及原target/domain；以纯保存数据重建方法门、宽度、同law32/CE和非空编辑，固定决定后仅继续8棵retained-dev真实树。不得重新运行inverse、重新构建已完成16树或挑新的幅度/参数；原exit1必须保留，恢复是独立正常请求与新增真实成本，不能回写原作业成功。

## 证据

独立检查08afb8c0cc946ea197e61b8b138fc85cbbd86bd6：44项身份/文本/整数计量核通过，1项实际endpoint接口阻断；另保1项已纠正的reviewer文本探针假阴性。上述44项不能替代失败接口或实际科学验收。原source、INPUT b8f42dd6859b75c30ba731894b829bd5d566f34d、PROCESS4c1c2a9b0ba2934483824573b6a8f894011cb007、合同d23f46fd5aae84f751c57534997874cfa6126db3、预算0eac345bc2af9c06377233553d1b8af329ac939b均不改。
