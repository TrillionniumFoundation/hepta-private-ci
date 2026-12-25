# 固定六点：完整装配与七个请求

本包只保存 immutable Git blobs 并全文回读；当前没有主机写入或任何 assembly、metadata、资格、模型、AST、H/ref 执行。Root 使用已有 create-only 装配器，不新增 owner。

## 完整输入表

两份 MATERIALIZATION_MAP 各172项，逐项列准确源/目标路径与 bytes/SHA。146项复用已实际闭合 external155 冻结树，26项为新/替换blob，两profile联合29个新staging路径。NEW_BLOB_PAYLOADS 给出全部29个blob与拟物化路径；materialization_required=true 不表示主机文件已经存在。

Root须完整读blob核bytes/SHA后创建新普通文件，并对旧146项实际复制时再核完整字节；不用硬链接。初始payload：old1347910B、sharp_quarter1348002B。各 SOURCE_PLAN.json 放在对应profile根，不能放入 frozen_v1。

metadata保留原物理解释器和自然epoch检查，原703集合/上游首末；只新建 RUNTIME_EXTRA 与 SOURCE_FREEZE 两件，总174。保持8MiB源树、1MiB extra、65536B freeze及4MiB metadata结果帽。不能复制旧freeze冒充。两个profile的shared payload除RAY_INPUTS/RAY_H_STATUS/RAY_DISPATCH之外逐字相同；同一epoch下新runtime-extra也须相同，freeze本身因位置和profile pins不同而不同。

## 七个 typed 请求

REQUESTS.template 封定 argv/cwd/key/资源。Root只替换明确的未来实际SHA/ref占位；metadata请求已经绑定完整SOURCE_PLAN SHA。顺序为：old metadata、sharp metadata、一次interfaces12、old prelaunch/science、sharp prelaunch/science。

一次12格式资格必须在两个metadata实际完成/全文核验之后，以系统 /usr/bin/python3.14 读取两实际freeze、原158 stdlib首末，并仅解7 synthetic NPZ。无真实训练archive、模型或AD。输出共同 qualification_run_v1/RESULT.json。

Root对两棵174文件树各完成普通ref全文/Git blob验证后，分别填PUBLICATION.actual.json，并绑定同一个真实12例H/RESULT。模板null刻意不能通过实际gate，不预填未来成功。资格失败、源码不等、原两流未EOF时不得启动物理science。

metadata、prelaunch、science均使用已固定 physical venv/bin/python；collector只通过原sys.executable启动原child。禁止用系统Python代替物理venv。七请求cwd均为 /home/qian-qi/.cache，所有输出/cache新位置、独立key；不自动重试。Root保留原request/digest/整数退出码、complete/durable/terminal、完整stdout/stderr与EOF。

## 固定费用和实际出口

纯资格100s post-stdout、H120s/512MiB/CPU100，1个RESULT≤1MiB；158 runtime每遍30395828B，共两遍；两个源树各首末。7 synthetic archive总≤2870000B、widen attempts≤688128。旧32/external24不重跑。

新非科学metadata H180s/512MiB/CPU100，独立prelaunch H120s/512MiB/CPU100；这是本次明确固定上限。每个物理profile严格沿用2400/2640/2990/3000s、2GiB/CPU200、4GiB总输出和196文件帽；不等待耗完时限、不把两profile放同一资源请求并发。

每profile按7103/8207/9301三点固定k0，fresh baseline/21-role完整恢复，原五门及同权重四门，训练域full96 p/4保留。历史9216 reverse与本次0 reverse分列。H0是技术闭合，九门需读每个实际评估；None、数值拒绝和失败费用原样保留。

## 审阅材料与边界

原bootstrap/ownership/prelaunch、完整物理epoch及原数值核不动。各批MF/BLOB_INDEX与本包审阅文件不放入运行树；完整运行树仅map列出的172项加metadata两件。LOCATIONS.proposed等旧未消费文档仅保留来源，实际位置只由新SOURCE_PLAN→SOURCE_FREEZE.locations定义。

STATIC_MAP_CHECKS只做JSON/文本/bytes接线核验，不运行候选。现有peer已审core/admission/parent；最终资格/入口/map继续由Root正常审阅。不给全模态、未见域、whole-HIA或生产采用结论。
