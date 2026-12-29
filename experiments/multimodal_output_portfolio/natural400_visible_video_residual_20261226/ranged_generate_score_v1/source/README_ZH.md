# 新 Range 观测的三臂生成与延迟目标释放

本候选仅新增来源准入、生成封口和私有目标格式适配。25 个原数值/媒体/保全 Python 成员逐字继承原 fresh V2；尤其 fresh_generate.py、fresh_score.py、video_residual.py、conditional_repair.py 未改。候选尚未生成、评分或读取新的私有目标。

## 实际计算

固定 16 个原已注册视频/participant，消费成功 Range encoder 的 64 个实际 raw/unit F32 对。原 encoder 的 processor/model/pooling 和64次前向不在本角色重跑；它们的实际完整原件与成本通过成功绑定保留。恢复原文本接受 owner d891bc… 的17块825327个原F64词，无初始化重建或新训练。

每行先真实计算一个原 root anchor，再固定生成不修、完整视频修复、收费可见 router 三臂。三个实验臂复用这个已付的 root，实际生成工作按此单列；部署 tariff 仍给每臂收完整 static15，不把共享实验准备说成部署免费。修复一整段16块的费用为1，router费用为1，均乘原精确PRICE=1/2000，加原setup/copy费用。16tick/QVI、actor、innovation、C0均实际0。Hepta兼容路线与完全同决策便宜直接实现只作原保存payoff的解析费用/NDU比较，不伪装成第四个执行臂。

令 r 为实际收费 router 修复的行数，0≤r≤16。生成包装调用560+18r；评分176；合计736+18r，上限1024。它不等于底层所有函数/算术次数。512次codec.decode是源结构可推的内部次数，不是额外仪表实测数。全成功时原Store capture预计1723+36r、event740+18r、frame2463+54r；失败账本从真实返回累计，绝不按该表达式补数。

## 私有目标顺序

公开阶段只读原成功控制、manifest、source身份、观察payload与embedding。公开member表允许验证private commitment和路径，不打开private正文。首段来自已成功 saved-admission v2；其余15段只准入明确的 c36ab08a… remaining-v3 source和其原15输出路径。旧full-GET prepare门没有运行，也不被本候选冒充通过。

完整48个bundle和192个硬payload都返回并保存后，关闭生成Store，按完整frame校验并展开原all-generation snapshot，核每个实际硬payload与导出原字一致，保存GENERATION_CLOSED。评分Store单独创建。只有此时审计钩子才允许打开16个TARGET_RETURN和64个target payload；全部原字先保存，随后核公开SHA承诺、固定ordinal/id/participant/split与原归档成员。不会再选窗、读完整CSV、下载媒体或重跑codec提取。原评分中 target decode 与实际硬质量计算仍实际付费并逐返回保全。

数据producer的target返回JSON包含原私有row/trace；这些原件仅保留在owned输出/完整私有归档中，不作为公开Git正文。公开RESULT只含质量、费用、身份和计数，不含原caption正文。所有生成在任何target评分之前固定，不用本cohort结果反向修改算法、权重或选择部署臂。

## 上游门与尚缺的实际绑定

实际运行必须有根先接受的完整encoder正常exit0/全日志/原归档/257原返回读回，以及16个producer真实成功门。当前代码不把任何未完成模型、窗口或encoder候选当成功。实际encoder接口修订须在单独原源码发布中完成、由root逐字审过；本输入授权完整绑定其source manifest和全部source成员，并另外固定七个旧数值成员的原字身份。配置不能更换这些64-forward/processor/pooling算法。完整owner原字导出也须来自原已接受capture，不得按编辑code重构参数。

本候选消费已有embedding，不再载入1.5GB模型；模型15资产的成功/前后完整身份来自原实际encoder gate和root原件验收。当前生成进程独立复核实际Python、全部39包版本和10个transformers源，科学需要与历史旧venv路径复原分开。没有模型下载或安装入口。

## 运行与保全

新独立normal角色，先root发布并绑定实际input SHA，才允许执行一次。原key/output固定。300秒工作/330秒child等待/450秒normal、1CPU、normal3GiB/child2GiB。生成返回384MiB、评分返回128MiB，普通输出192MiB；原64MiB单帧完成后准入和1MiB尾事件机制不变。896MiB完整prefix、1GiB ZIP、4GiB free。它们是工程准入上限，不是任意输入的完成保证或峰值内存证明。

正常返回与保全成功计数分开。失败时两phase的meter.finish/store.close、source-after、PROCESS、science manifest、outer manifest/ZIP与receipt各自独立尽力执行，不能前一步写失败便跳过后续可行保全。root必须再观察真实normal终态和完整归档；仅RESULT或child exit0不足以认定通过。所有原失败源/输出保持不变。

## 结论范围

这里只测试原固定观察可见修复与条件付费分配，不声称16tick物理细化贡献或基础模型完成。原三臂scorer是精确有理质量加F64 entropic汇总；未新增严格CE外包或总体泛化证明。所有16参与者是原固定prospective cohort；publisher的train/validation字段只是来源信息，不重命名旧已暴露train8/eval8。

### 监督器与 child 的地址空间

监督器在派生 child 前把自身可继承 RLIMIT_AS 固定为 2 GiB；child 继承并读回其 2 GiB 上限。派生成功后仅监督器自身降为 512 MiB 并保存实际 getrlimit。normal cgroup 共享 3 GiB。不能先把父进程 hard limit 降为 512 MiB，再让 child 试图提高到 2 GiB。此为新执行器的发布前静态修正，不改科学次数、旧源码或任何已执行结果。

### 容量口径

原 Store 在完整返回后才检查 raw cap，因此按每阶段最多跨入一个小于64MiB的完整帧再加1MiB尾事件余量预算：生成最多449MiB、评分最多193MiB，普通 Output192MiB，合计834MiB。896MiB prefix 另留约62MiB给源副本/manifest/最终控制，1GiB ZIP容许文件头，4GiB free同时覆盖完整输出和副本归档。此为固定格式下字节准入的保守分项；若 graph/单帧/最终化容量或时限先耗尽，结果仍是原失败，不保证成功完成。保存所有原参数和逐返回内容的成本没有计作免费。
