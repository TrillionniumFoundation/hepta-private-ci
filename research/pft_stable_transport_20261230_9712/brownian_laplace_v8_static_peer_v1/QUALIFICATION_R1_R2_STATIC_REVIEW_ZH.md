# Laplace V8 九例检查入口：独立静态复核与R2终审

## 结论与历史

最终tree `8ec4ec9f09e594d9b8974c94f242b2b6f4971e8c` 的checker、请求、协议、freeze及changelog已核对；freeze4/4逐SHA/bytes匹配。未发现剩余静态阻断。checker为20299 B，SHA256 `c82ffa326a352230076cfb86b59cb9b1327eb741d6476d1ba560d31a994bc7cf`，blob `6ee09597c73938389a957bcc73dc99aaa500496a`。生产核另由tree202b41e7edce1025e15188d6dd64a0fb6a79b240的独立peer覆盖。

原R1 tree `e3be675111598dad918ec8a4ec3b737a517a41ac` 的5件已全文读完。其checker20273 B/SHA8c1a9ea308458f9d3d7160a89a1e7f3b98e70e3ecf575c4979bbb758230a113a存在失败留存缺口：core返回只存局部result，record.core_result到预期状态断言通过才挂载；wrong status或本应拒绝却返回会遗漏完整返回。此发现已在任何执行前交Root。

R2仅在core_returned++后增加26 B的record.core_result=result;，完整新源严格等于原源这一处替换。原后续同值赋值保持。原request同blob，协议仅换R2标题并追加修补历史，其他算法、9调用、预算、阈值、1024项全部不变。R1历史保留，问题已闭合。

本人没有编译/实例化factory，没有调用production、checker或oracle，没有运行Python、资格、模型、云任务；没有移动ref。静态结论已在Root唯一执行前交付。

## 独立oracle与负mu

生产用96项atanh及256dyadic舍入；checker用准确有理ordinary-log，z=(m−1)/m、m=2或3：

L=Σ[j=1..1024]z^j/j，
U=L+z^1025/[1025(1−z)]。

余项分母均≥1025给出上界，z>0保证尾严格正。checker不调用生产log/sqrt helper，也不从生产端点构造参考。

前两例参考k1=L、k2=2L、v=1/L²、mu=1/(2L)、sigma=1/L，倒数端点反序正确。第9只取第一例完整成功后缓存的ln2包围：k1=2L、k2=3L、mu=−1/(2L)，其mu区间为[-1/(2L_lower),-1/(2L_upper)]。缓存缺失就失败，不重求ln2或新增第三个级数。

包含门逐上下端要求整个独立参照盒包含于生产盒，不是只测交叠或float点；负mu例还要求生产mu上端<0。解析、规范化及cross-products均用BigInt；科学值没有转Number。

原8请求逐对象与原3654 B原件相同，第9仅追加。新4089 B原请求与checker内嵌REQUESTS_TEXT严格逐字相等，含末尾LF。

## 位宽及计数

级数与尾共用分母m^1024·lcm(1,…,1024)。令L_n为LCM，则L_(2n)/L_n整除C(2n,n)，二倍递推给L_1024<2^2046；m^1024<2^2048，所以分母<2^4094。1025=25·41也整除L_1024，尾仍有同界；U<2给分子<2^4095。4096-bit规范series门足够；倒数平方参考8192-bit、临时16400-bit分别计量。gcd有每调用和累计余数步数门，不把约分内部成本算成零。

每个log oracle：1024×3+5尾界+12参考变换=3089次主要有理操作。第9缓存变换14次，共6192。oracle参照调用3次，但log级数仍2次、2048项，这两个口径不能混同。

9个核心调用预期5正常返回（3 enclosed、2 not_established）、4 InputRejected；主要Work19800，25个series、2400项、20范围缩减、6 isqrt。成功路径checker的check调用另手计78次；它只是静态数量，未增加任何case或资格。失败后执行其余预定不同请求不是重试；失败请求、失败oracle不得重新求值。

core有理输出以2048-bit规范门接收，这是本九例checker范围，不改production一般8192-bit合同。十进制signed分子、正分母、gcd和cross-product方向均正确，负mu不会遭无符号解析误拒。

## JSON、失败留存和预算

R2在任何返回状态断言之前保留完整core_result，trace从调用前即挂在case。独立log包围和五个参考盒用规范hex保留，core结果及trace原样保留；无裸BigInt进入JSON。预期拒绝保存异常类型/有限原因及完整core trace。

单案caps为65536/65536/16384/16384/4096/4096/4096/4096/65536，总245760 B；非case元数据8192 B，连接额外10 B，完整result另硬门262144 B。ASCII检验使字符长度等于UTF8字节。单案超cap明确failed并置complete_diagnostics_retained=false，不能计case通过；总cap同样返回失败投影，不会删掉结果后称全通过。

512KiB为Root预先批准的总留存预算。checker只强制case/meta/256KiB result；外层源冻结、工具回执、成本和终态另256KiB必须由Root入口核验，不应说此函数单独实现全512KiB门。cap异常的失败投影如实表示诊断不完整，不自动扩预算或重跑。

源本身只定义factory，普通run仅一次；没有I/O或clock。API的任意core对象不能自证来源，外层需先核固定production与checker源。普通JSON是前提，不提供恶意getter/Proxy沙箱保证。CPU/RSS未知为null，Date.now只观察，不继承Python的OS预算或执行资格。

## 最终意见

最终R2闭合唯一的正常返回失败留存缺口。oracle独立性、负mu端点、所有工作计数、固定请求保留及分层输出预算未见其他实质问题。可由Root按冻结对象决定唯一实际准入；本人0数值执行，不预写passed。
