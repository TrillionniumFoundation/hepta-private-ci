# 实际结果独立核验架构

核验器只读冻结产物，用stdlib／NumPy及已审阅的纯数学核；不导入field、fit、实际执行器、模型、tokenizer或网络客户端。字段名最终以actual seal为准，缺证据时明确unverifiable，不用success布尔值补足。执行完整、证据核验通过、科学成功分别报告，检查数按本次生成。

## 绑定

外部指定seal与PUBLIC_ARTIFACTS的SHA；拒绝重复JSON键和路径逃逸；逐文件核对完整白名单、字节数、SHA、源码、候选原始数组、父模型／tokenizer、第三段数据协议。私有回执仅用于隔离视图的投影检查，不放进公共包。FIELD必须与已接受fit结果的candidate_sha256相同，源码和all_cached_checks绑定。

## 面板数组

- 每panel保存实际context、labels、行序、父hidden、父selected logits、冻结log质量、完整logZ、真实标签logit、冻结top1 token和max logit。
- 保存实际adapter hidden、同次base selected、edited selected、全词表base／edited摘要和exact_reconstruction标志。压缩只有实际冻结列逐字相同时成立，否则保留失败全输出。
- 保存门的distance2、active、gates、correction和对应调用ID。完整FIELD保存原型、半径、标签、幅度、原系数和dtype。
- 零行保存同次base／edited逐行全词表摘要及内存字节比对结果；不需要保留100MB全词表。可写列字节由核验独立重算；未保存的冻结列完整身份仍依赖执行记录，应明示。

## 数学核

给定父可写z、实际可写v和冻结桶b，logZ_old=LSE(z,b)，logZ_new=LSE(v,b)。标签可写时减对应logit；否则减保存的冻结真实标签logit。完整KL为logZ_new−logZ_old−Σp_old(j)(v_j−z_j)，j遍历可写类。top1比较可写列与冻结最大值，平局按原token ID最小者。

分别重算teacher路径、保护max logit／max|ΔNLL|／top1、旧96、两组已暴露64和第三64的平均ΔNLL；原门不加数值容差。风险按实际ΔZ平方和/(2N)，旧96门2.5e-5。每行field预测与实际F32输出独立比较，不再套恒定HU。

独立实现紧支撑距离、严格边界和rank-one残差，不调用field.apply。先比较active集合，再比较连续门和残差；模拟同次base F32转F64加残差再舍回F32，核对实际可写列。全零旁路的源码、位型和成本分别核对，不能以零输出变化推断没有门／ratio计算。

## 真实生成轨迹

实际free_greedy参数只能是prompt、max_steps=33、EOS和field，目标留在loop完成后评分。每步保存prefix flat+offsets、hidden、父／edited分组logits、门、发出的token及call_id。

核验逐步要求：第0步等于绑定prompt；第i步等于prompt+前i个实际generated token；该步token等于实际edited全词表argmax；EOS立即停，否则只固定长度停。与target不符不能作为停因。最后才核对33-token目标包含EOS完整匹配；teacher路径概率另算，禁止用teacher_implied_greedy替代真实轨迹。

## 计数及限制

保护16、calibration64、transfer32、两组暴露64、第三64共304行。若保持16-row batch，质量阶段共19调用；33步teacher加真实生成L步，则每臂backbone/head为33+L+19，prompt为33+L+304，input_tokens为33×128+33×32/2+128L+L(L−1)/2+304×128。若实际固定batch不同，按归档batch表推导，不硬编码旧实验211次。

门调用、距离对数、ratio／correction算术、活跃写回、复制字节和网络callback单独累计。网络请求／响应按ID核对输入摘要、返回值被实际消费、payload字节、RTT及服务时间；无网络时明确0且不声称物理分布式收益。父生成长度可能不同，不能用总墙时比值直接宣称等工作量加速。

父参数／buffer、训练／梯度元数据与执行路由恢复必须完整；失败保留partial trace与成本。新面板token、offset和重复控制在不重新分词下核对，语料到token的执行真实性仍依赖冻结tokenizer调用。时间／RSS属于执行记录，核验不重测。第三面板曝光后不能继续叫未见验收。
