# 新profile资源、完整原件与拒绝边界

以下为硬上限，不是实测耗用或完成预测。旧H2/Joint/active的时间、压缩率、峰值不能证明本片完成；当前共享空闲内存也不是已分配资源。

生产者ROG原环境：work3600s，closing900s，entry总4500s，normal4800s。
parent CPU4200/4500s、AS3GiB、单CPU；原native另CPU20/25s、AS128MiB、I/O总60s、单command5s。
各进程AS不是聚合RSS保证；normal聚合3GiB可更早失败。root须核当前主机与并发。

unique raw23GiB、evidence24GiB、run metadata128MiB、ZIP_STORED25GiB、现场free64GiB。
normal每流8MiB为完整回读准入上限，不把截断流当成功。普通文件64MiB、archive report128MiB、receipt2MiB；logical16384、evidence files200000。
source64MiB、selected NPY目录总14MiB、pre-input VM1GiB。
每图projected nodes2MiB、parts8、pool32MiB、dense实例128/words1Mi、stencil实例16。
全skeleton node bytes16GiB、全stencil node bytes128MiB。各分项与总门取交集，不声称同时饱和仍成功。超门保存失败前缀，不少存原对象。

deadline在首次work结束/到期时固定为min(entry+4500,math_end_or_expiry+900)。
到closing期限立即终止本run拥有的native child并os._exit(124)，不进入ZIP异常unwind重I/O，无新grace。仅先前durable前缀有效，没有receipt不能PASS。

独立reader另normal：wall3600s含封档、CPU3300/3500s、AS3GiB；输出256MiB、ZIP272MiB。逐图关闭，不缓存全档所有raw。当前IO带宽下无完成保证；超时即未闭合，不重跑科学。

## 调用与算术分账

5N2、10root、80physical child、1280q.step；common40与active80完整candidate，无额外warmup。
每四模态numeric selected=768+8000+6144=14912。
child candidate tanh298240，flow tanh另298240；common candidate149120；head numeric tanh90×31360=2822400。
这些是上述调用子计数，不包括q.step/initial等其它非线性，不能再计为新增named调用。
原input65/checkpoint61分别保全。8public decode与F32提升真实发生；没有encoder模型forward。candidate整块不按gain比例折价。

## 完整图和体积

原27类、1M nodes、16MiB数组等typed门不放宽。复用原无损dense/stencil表示，tuple/list、array词和alias不变。
每次返回独立图；汇总存entry引用，不拼80个对象巨图。audio共享ids tuple不能被复制无alias后冒认原图。
原请求/返回ACK前完整图与原对象比较；blob全SHA/EOF；文件、目录、父目录fsync；INDEX和comparison同样保全。

ZIP不依赖压缩率：24GiB evidence+128MiB metadata+200064个有限短路径local/central headers严格小于25GiB。source另64MiB，reader另计。64GiB现场门不是免疫其他共享任务耗盘的保证；任何实际异常保持。

内存不得用CAS大小或LRU预算冒称RSS。旧owner共享固定引用、center16context；每case结束释放。单图/AS有真实硬门，但本新profile无实际峰值证明，不能仅以shape推定成功。
全档归档、typed读回和实际normal都是后续必要门，source approval不替代实际。

## 云边界

本片超public600/art32MiB和privateCPU600/art96MiB，固定原ROG环境/native。不可静默换云、改权限、裁原件、缩门或套旧压缩率。不同后端须独立新profile。

