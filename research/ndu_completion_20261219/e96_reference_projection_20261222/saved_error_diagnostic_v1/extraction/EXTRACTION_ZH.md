# 原始保存行与实际参数字的薄消费
SOURCE ONLY；当前只完整静读已冻结源，不读活动 science_run_v1。

## 固定参数字
coordinate_order 的实际 schema 是两个块描述，不是96个名字：
theta.image_refiner__2__bias[64]，theta.image_refiner__0__bias[32]。
该值已从真实 vertex_lp_fields.py（f55397b0…58a44b）核读。
每个实际原字与候选字由规范 hex 直接变成整数比，不调用 float.fromhex、RN、nextafter 或新 dot。
保留 signed zero 的字符串身份；非零坐标只重新核存储差 s、盒、原 saved actual_steps。
完整消费1536 hard+512 root的已保存向外界，再核 p>0、p/4。此举不是再次执行原独立word verifier或矩阵乘法。
报告全96 z、u=rtz、s、e=s−u；不消费原g，g·e明确null。

## 行配对
原TRACE即使后来进行了CE，仍保留CE=None；用原同ID、同seed、同input_index和两payload SHA连接独立CE_TRACE。
两角色每行五个cheap值与原paired差逐项精确核，保留所有负值、TV原值和改图像数。
TV只作为已保存指标消费，不在此重建320叶law或新图像。
每端141个保存节点供MAC窄公式，未重新读取NPZ或调用编译器。
原cheap通过时必须512完整CE行；否则保留所有原CE空字段并且不构造根值。
每个summary的所有512行均重折叠，原逐行向外root moment和conditional CE平均必须逐字整数一致。
Root CE值本身只消费已保存区间，不再log；原完整父端H/NPZ/payload验证是外部准入前提。

## 原门不改
SUMMARY独立接受的三门和DECISION真正五门分别核验。原五门结果、首过选点、缺CE或被拒状态不被新epsilon诊断改写。
精确mean correct/quality/pixel/MAC与所有负行保留，均值不等于逐输入Pareto。
新增固定epsilon和误差分解是保存值诊断，未回填原模型输出或新增接受门。

## 预算与失败
本块只用已冻结三个小核的Work；普通need异常仍由调用入口锁存为first_error，不依赖只记录预算异常的Work.first_failure。
每行所有cheap dyadic输入1312位，字值/方向1312位，p8192位；原期望没有被浮点容差代替。
有限512均值先保留dyadic精确，MAC归一化的逐前缀投影按同160bit整数累加后除512。
返回Fraction和检查整数仍16384位，无字典消元或512个异分母MAC和。
完成位帽检查不能代替来源完整性、解压上限或最终H门；这些是下一薄入口的职责。
