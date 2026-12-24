# 固定pure-interior alpha=0后继：最小核

本次方向是原数值任务的strict_interior提案，alpha预先固定0；原uniform主目标、r=1/16、eta=5、epsilon=1/512、3seed/512 IDs/96列和8个k保持。它是新的训练域proposal，不按USPS挑参数、不把旧失败改成功。
已完整读取三份原interior文件893525字节，固定字段point_hex各96项；原primary文件只由原MF定位身份，不作为新优化输入。新source/actual结果身份必须独立。
核只调用原dyadic_vertex_check.verify，传primary=None。原核逐条重新核2048有理行及uniform目标；没有LP、AD或新模型。成功须原selection=interior_certified_only、alpha精确0、一次完整candidate扫描。
原核以零dual重新计算合法上界||g||1包围；新gap通常更松，不能沿用旧mixed近最优gap。pure-interior不声称uniform最优，也不能凭历史interior标签免去实际全行核验。
如果新核未证实严格root方向，保留原完整分类与负行，不以预期掩盖；字段positive_direction_verified并非预填true。预算/位帽/输入顺序与原checker相同，原数据不变。

## 下一薄接线的精确变化面

| 入口 | 最小变化 |
|---|---|
| 原word_lineage | 仍完整join旧numeric H/result/MF/独立check和products；追加三interior的whole pin、实际API attempted/returned/saved身份，旧mixed point仅保留来源，不当新方向 |
| WordCalls | 增interior_reference_check三API；每个声明完整196704原系数和独立全行算术，正常登记scalar<1000000，不隐入零成本matrix_prepare |
| word_matrix_study | 每seed先用原gzip、原admit调用本核并保存回读；仅严格准入时再用原6个matrix_prepare及24form+24独立verify |
| 原word entry | 新独占root/key/AUTH与来源pin；完整57API/66输出，文件帽明确64→68，原900s/4GiB/CPU100和192MiB输出帽保持 |
| 模型准入 | 待新word真实H/完整66原件到达后绑定新来源；原字值和五门算法不变，新24槽仍按原k-major/首五门通过停止 |
| 保存值后诊断 | 从新试验所有已完成原件核固定epsilon真实robust；未运行和cheap拒绝CE保留，不伪造全24端点 |

3个新check每个重新读一遍原2049 records；随后原两次word matrix准备不变，因此9个matrix replay+1个原products replay，仍低于原12流帽。ReadSet增加3个interior文件，16→19，首末字节123010878+2×893525=124797928<128MiB。
新增检查使用原160-bit向外乘积，3×(2049×96+96)=590400个包含乘积；连原48字值扫描，总10027584个包含乘积。另有来源解析、exact uniform p/4和Word操作，均保留原分账；不冒称硬件FLOPs。
原Word stage54API变57；新增3个完整checker返回在原每API1MiB帽内保存，超限真实失败，不静默扩大。新全流程实际费用必须重新记录，不能把原实际70秒当新运行时间。
本核source-only，不是新word/模型执行授权。薄入口/请求仍待独立冻结；没有新actual_H、witness、F64参数候选或科学结果。
