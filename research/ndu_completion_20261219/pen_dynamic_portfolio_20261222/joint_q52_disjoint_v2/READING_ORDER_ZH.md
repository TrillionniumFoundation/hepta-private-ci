# Joint Q52 + 永久分工候选：完整可调用源码交付

本包是未执行的单一科学候选。旧动态训练 H0、CAL 拒绝、旧科学 H1/QUALITY=false 都保留。原 generator、冻结 HEADS、三种 allocation、同一 μ 的质量门没有修改。本包没有运行 Python、资格例、训练、模型、宿主或 H，也没有写普通 ref。

## 为什么是这一项后继

原已保存诊断有1066/1536个独立clip后的动作分数不属于合法二元联合错误分布；这说明输出可以自相矛盾，不能单独证明它是CAL失败的唯一原因。原candidate双错增加1，128个共同μ顶点的联合矩差下端点均正；第二输出风险支持为+1/512。均值风险净0和很小的正规方程残差不能撤销失败。

四类one-hot目标在同X/λ/不惩罚截距时与旧三目标raw ridge仿射等价。本候选实质变化是：每动作统一投影成一个四格概率表，以及suffix/root/内部验证的永久角色分离。没有把目标重命名当作已获改进。

## 精确科学顺序

B global pairs256..383仅拟合64和46 suffix，384..447仅拟合44 root，448..511仅内部筛选。每个suffix须先create-only写入、文件/父目录fsync和完整读回。root targets由这两个最终suffix在root64上选择相应真实保存终端one-hot构成。root后不重拟合suffix，三阶段及whole bundle永久冻结。

内部64对完成全部两阶段预测后才将其标签传入原同μ门。它失败即完整park，额外parent CALIBRATION和teacher13..15文件都不读。它通过后仅一次原CAL128判定：原固定静态对照选择、candidate相对该静态和anchor48的全部原门均保留。没有新的CAL阈值、重复候选、UJI或test分片读取。

源ALLOWED_PROJECTION本身含历史B/CAL标签，parentRESULT也含旧CAL工作；本包明确保留此曝光事实。角色分离是程序的数据使用合同，不是声称这些数据从无人见过的统计独立测试。root只有64行而有224维，可能有较大方差。λ1和有限正规方程残差不证明风险预测或目标有效。

## 数值版本

选中的profile是原始有限F64、|score|<=2^64的exact Fraction四维Euclidean simplex投影，随后Q52最大余数分配。平局按[00,10,01,11]原序。所有显式Fraction结果<=1200位，乘积<=2400位、差<=2401位；超域/非有限/超预算拒绝并保存前缀。概率质量非负且精确和为2^52，M和两个风险由同一质量表派生。

NATIVE_NUMERIC_BOUNDARY.md另给未选的raw先RNE到Q52、checked-i128投影版本。它的中间整数<2^120，相对选中投影的L2和TV界<3/Q；那是数值误差而非统计β。它会改变边界上的路由，不能静默替换本候选。当前没有1200位Fraction的native/HIA实现。新PNPJS002/PNPJY002格式不兼容旧Native14。

## 真正入口与复用

run_saved_joint_v2.py由原run_saved_dynamic.py最小差分产生，原Reader、NumPy loaded-file/maps Epoch、实际线程/舍入检查、create-only writer和失败尾部原样复用。新pen_joint_saved_v2.py只投影已保存Teacher和已保存HEADS score/class；不计算新HEADS预测，不重放模型，不新增Owner、exp或log。

最大读取13个保存文件：旧动态FIT/CAL/RESULT及teacher06..15。内部拒绝只读取FIT/RESULT和teacher06..12共9个。每次只验证选中512 B行/可选256 CAL行，原整个stream接受范围来自既存Root/reconciliation，不假称重新验证全部1280行。teacher12整文件原字被B读取，其中最后16行仅在内部通过后作为CAL解析；读取一个分片的字节和把某行用于拟合被明确区分。

23源+freeze=24个native文件296144 B，16个Python；无新执行层。固定H600/work480/final540秒、512MiB/CPU100是新运行硬上限，不是已经证明足够。普通返回读帽128MiB、最多192opens/4096readcalls，任意短读请求上界4GiB；独立Epoch帽2GiB/16384calls/4100opens。32MiB写帽，13文件各自帽合计19851288 B。按完整非短读及全部输出帽，104opens、229分块/EOF调用、47465184请求B。这些不是实际物理I/O测量。

## 阅读顺序与验收

先读PREREG、科学core/8checks、数值边界；再读saved consumer、entry与ENTRY_PARENT_DELTA；最后读PLAN、BUDGET、INPUTS、AUTH/request和freeze/map。8个新纯例预期45assertions、15次projection请求/9返回、3决策，0solve/0模型；源码尚未实际运行。3个真实拟合预定128/128/64行，每次8目标，永久HEADS只做参数校验。

任何失效、非有限值、资源门、写入、完整读回、close或末次Epoch失败，都必须保留原首错/前缀。晚期错误仍以实际H/manifest闭合为准，不能从先写RESULT中取成功。负的内部或CAL科学结果可在完整执行H0下保留，但不允许派发后续native或改变门。所有actual槽当前为null，Root是唯一实际dispatcher和普通ref写入方。
