# 成本、失败与资源身份

## 1. 真实五阶段成本

下表使用各 phase 的原 ENTRY_RECEIPT，而不是把优化内核时间当作整项研究时间。wall 是该进程内测量区间，未含人工/代理审阅、远端传输和等待；不能据此宣称完整任务在这些时间之内结束。

| 阶段 | CPU 秒 | 内部 wall 秒 | 峰值 RSS KiB | exit |
| --- | --- | --- | --- | --- |
| train | 16.822860414 | 19.564643746 | 50940 | 0 |
| fit_direct | 1.890704291 | 1.997029404 | 45404 | 0 |
| fit_adam | 1.856836509 | 3.136807479 | 43068 | 0 |
| selection | 1.169157812 | 3.085318299 | 41452 | 0 |
| test | 27.610503992 | 42.017125434 | 56632 | 0 |

实际 TRAIN 原 Actor predict 57,635次，selection1,683次，TEST19,343次，共78,661次；每次另有一次明确计数的 head重建检查，共314,644个word比较。TRAIN 的128受限DP与128自由终端诊断DP是共同teacher成本。fit worker 的model/teacher/PMF调用均为0，不等于整个研究没有模型或oracle计算。

条件PMF实际计算为selection640、TEST16,384，共17,024。TEST的16384次包括相同参数标签的完整计算请求；已保存分布身份另外核查，未把重复输出包装成更多独立信息。NDU里的logical calls是环境决策次数，不是这些规划/训练CPU成本的替身。

## 2. 优化内核与验证成本

| 区间 | direct CPU秒 | Adam CPU秒 |
|---|---:|---:|
| 优化内核 | 0.004515368 | 0.112185333 |
| 共矩阵 exact SPD验证 | 1.732413623 | 1.631659003 |
| 最后 exact certificate | 0.068000406 | 0.043497329 |
| fit内部完整计时 | 1.877605538 | 1.846801764 |

这四项属于不同计时scope，不能只引用第一行作整个研究的速度比。直接法的数值优势是以较低的编译目标和紧的全球证书结束了该目标的优化；端到端质量仍按原门失败。native HIA LDL/解算器资格是另一项研究，不包含在这里的 NumPy 结果中。

## 3. 原首败与修复轨迹

初次解析资格 q1（job1a2afd3775a-d253-2acce）因缺少threadpoolctl在依赖加载层失败，尚无真实world/model/fit/PMF。原源、请求、失败和日志均保留在私有准备归档；没有将它改名为成功。

修订v2固定官方threadpoolctl3.6.0，任务私有原模块50,722B，SHA12fb9526b6a74d2e686b7ec148dc165c3587999b14fa86984aa180e10802400b；原Pythia环境没有被覆盖。独立静审还修复三处阶段边界：prior receipt实际消费和前后核验、ASSETS after核验、候选封存验证之后才读truth原bytes。修订保留旧源和精确diff，没有修改原数学目标、world数量或优化预算。

随后两个独立资格终态成功：

- metadata门：16个确定性夹具（5正、11反），0真实science；
- analytic q2：4direct+4Adam合成解算、16,384次合成更新，8合成pair、121,200区间/平方检查、15,150moments、30报告及10guards。它不是本轮真实训练的4,096次Adam，不与真实world计数合并。

真实五阶段在这些资格及父代理审批后各执行一次。selection期间H连接中断，但只保留原job1a2aff9797a-d253-2b0f7的unknown状态，恢复后查询原终态；没有重发科学任务。TEST同样只有job1a2b0126912-d253-2b2c0。

## 4. 云优先与实际环境

执行前已通过官方hepta-compute evaluate查询Colab/Kaggle。固定记录的观测时间为2026-12-26T00:42:02.300177+00:00（纽约12月25日19:42）：3个Colab为AUTH_KEYRING_LOCKED，3个Kaggle为HTTP_ERROR，0ready。没有登录绕过、凭据变更或分配；批准使用数据同位的隔离ROG环境。

Python3.11.15、NumPy2.3.5、OpenBLAS0.3.30/SkylakeX、线程数1，实际NumPy扩展及私有threadpoolctl均以原字SHA绑定。入口设置RLIMIT_CPU、AS、FSIZE，并记录实际返回的进程限额与RSS；h请求有CPUQuota/MemoryMax/nice/outer timeout。未取得独立运行中cgroup快照时，报告只称“已提交资源约束”，不将其写成独立证明的enforcement。

原 provider 公开投影：[PROVIDER_SELECTION.public.json](PROVIDER_SELECTION.public.json)。本记录只为这些已完成阶段选择提供身份，不声称云资源以后仍不可用。

## 5. 归档及不变性

TRAIN与selection的全部封存文件、两fit完整输出、TEST所有world record/配对矩/30报告/六primary/24经验表、请求/审批/可信终态及原资格首败，均保留在完整私有包中。SHA256 a9cffc925331d080870f415aacbf1a4dcdc7f2b52c204b1cc64449919d223708；38,995,076B，3,831成员，逐原文件before/during/after、成员SHA和CRC通过。整套环境、大型训练wheel、target和整仓不进入该完整study包；准备原档案仍保留18,638B官方threadpoolctl小wheel。原归档manifest中概括性wheels-excluded字段只能按这个直接打包范围理解，不能声称嵌套包内没有任何wheel。

测试只读collector另核3,082 sealed payload、14,153,804B；2,048 source/candidate映射、4,096 law-record的D/A/zero分布相同。collector不重算PMF、模型或统计engine。公开发布保留原scientific JSON字节，不通过JavaScript重新序列化大整数；新表格是明确标注的近似显示派生件。
