# 单调 NDU 内层：一次 Colab 实跑与保存结果独立复核

## 已完成的闭合

固定十件科学源码及 CPU120 owner 的新内层菜单已实际执行并收回。正常请求为 `ndu-r376-monotone-inner-282018-colab-tomas-v1`，正常终态 COLLECTED，资源 phase=released，科学 submit_attempts=1、release_submit_attempts=1。五件指定产物和两路正常日志完整保存。

原始 RESULT 为 222145 bytes / 968995aa1c5f3b2f73ae4d7d85b2382a3faf81874d1a591a07cd5f255b65aedd。原菜单 20 个风险问题、10 个非法输入、2 个线性 H 问题，共 1593 项检查通过；其中风险行 1581 项。正 beta 的 19 个问题各使用一次整数平方根包络，beta=0 使用零次；根二分、模型前向、训练更新均为零。

原科学菜单报告耗时 0.056867610000153945 秒。该数值仅属于小型有理代数菜单，不含资源分配、传输、独立复核，也不是大模型推理时延或持续研究时长。

## 原件与执行闭环

- execute：ROG durable job 1a2cb4db892-13a23-2bf1，H0，stdout7141 bytes，stderr0，两路 EOF、完整且持久。
- collect：ROG durable job 1a2cb54bc81-13a23-2cdc，H0，stdout10257 bytes，stderr0，两路 EOF、完整且持久。
- 内层 child returncode=0、reaped=true；stdout302 bytes、stderr0，两路 EOF；bootstrap FINAL 与 owner FINAL 均通过，独立结果 pin 相互一致。
- 原科学源码、bootstrap 和 owner 的执行前后字节及所记录的元数据一致。
- 原归档 306357 bytes / 02a85d39d59fffe01590cf46e3e1ff1a134e0e173ce182e264e6c4efd498752f，ZIP_STORED 的22个成员全部通过 CRC、索引、长度及 SHA256 检查。原 RESULT 作为独立产物保存，由 RESULT_LINK 指向。
- root 对七件实际文件均按固定版本完整读取；原归档五页、原 RESULT 四页完成连续拼接和整体 SHA256 核验。

此前 sunfo 请求在计划阶段返回 NO_READY_ACCOUNT / INVENTORY_CAPACITY_CONFLICT，没有提交科学菜单。随后正常资源发现中 Kaggle 三个账号均返回未认证，Colab tomas 的两份容量读数为0/0，root 据此明确选择新账号并建立新的请求身份。失败计划保留；没有自动账号轮换，也没有重放一个已提交的科学工作。此新请求不改变更早 R372 未决请求的状态。

## 独立数值复核

独立脚本 ROOT_SAVED_AUDIT.py 只读取本次保存的七件产物，不导入候选实现，不调用原求解器，不重做科学菜单。它使用 Fraction 运算和有理二次扩域的符号比较；新增平方根、风险求解、模型调用、训练更新均为零。

实际 ROG job 1a2cb587f37-13a23-2d6c 为 H0，完整 stdout253 bytes、stderr0。独立结果5310 bytes / 1e40ccbdceedb2a7244b66cbcae1b7d89b95b56d53f487ae4943b80475ef9030，1729项检查，零失败。1729包含原件身份与执行记录检查，不应全部计作新的科学算例。

逐式核对包括：

1. 固定输入、原始均值与方差、112位平方根区间及各仿射区间。
2. 所有 q 非负、零名义质量支持、总和为1及活动集身份。
3. 活动质量 P、活动均值和中心矩 D；h=(kP−1)/(P(D+delta))，k=1+beta²delta。
4. 阈值 tau=mu_I+1/(P sqrt(h))；活动与非活动坐标的阈值互补条件。
5. χ²(q||p)、严格风险球余量 beta²delta−χ²=delta h。
6. 对偶值、闭式值、截顶 X=min(Y,tau) 的原始风险值相等；h(delta+Var(X))=beta²delta。
7. 截顶密度 q_i=p_i[1−sqrt(h)(X_i−E X)]；原无约束概率是否非负的标记。
8. 冻结菜单预先写明的数值、置换、重复原子、现金平移、概率零支持、边界相等情形；十个既有拒绝记录和两个线性 H 的保存值。非法输入没有再执行一遍。

## 对方法的实际含义

采用的单调包络是 barF_p(Y)=max_{X<=Y} F_p(X)，等价于把对偶概率限制到非负单纯形。它保留现金平移、凹性和单调性，是全局动态备份需要的性质；原无约束最优概率非负时与 F 相同，其他情形改变目标值。

C12/C13 的 p=(1/4,3/4)、beta=delta=1 直接说明差异。原 F(4,0)=0，而 F(5,0)=(9−sqrt(91))/4<0；提升一个输出反而降低原值。新 barF 在这两处均为1−sqrt(2/3)，所以不存在该下降，但高输出坐标落在零权重面上，不提供严格的改善激励。正概率下界或单独质量约束仍有必要，当前菜单没有冒充已经实现它们。

这次闭合的是有限显式分布的内层风险实现，以及该实现的原件可追溯性。外层六个组合问题、真实同事件多模态联合分布、编码器充分状态误差常数、训练泛化和 HIA 原生性能仍需要各自证据。此前图像/语音训练的相同双臂结果及语音退化完整保留，不能用本代代数通过覆盖。

## 文件

ORIGINAL_ARTIFACTS.json 保存原 ZIP 的完整 base64 字节以及原 child/owner/正常日志；RESULT_ORIGINAL.packet.json 的 content 字段逐字保存原科学 RESULT.json（含原始空白），还原后的长度和 SHA256 必须与字段一致。ROOT_SAVED_AUDIT.py 与 ROOT_SAVED_AUDIT.json 保存独立复核的源码和实际结果。NORMAL_LIFECYCLE.json 保存正常计划、执行、收取和失败资源发现记录的非凭据内容。

本地执行器身份恢复失败期间，原件仍在授权 ROG 路径和已回读的 Git 提交中保全；这里不宣称新增 Library 文件已经落盘。
