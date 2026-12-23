# Stage A：单次共享图像输出 bias 提案（SOURCE ONLY）
原模型固定 a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891；原 STEP600 三 seed 与 data.npz 沿已审 input pins。
实际四 tensor：image_refiner.0.weight (32,90)、.0.bias (32)、.2.weight (64,32)、.2.bias (64)；隐藏 tanh，最后线性输出加 image_head 原logits 后 sigmoid。
模型字段在 theta ParameterDict，最后参数名为 theta.image_refiner__2__bias；只允许这64个实值发生变化。整个refiner共5024参数，单调用4928 MAC。
固定actor为原STEP600，不施加V3 scalar c；所有偏好、费用5e-6、风险参数5、合法菜单、q+ Q=2^52及18000路径预算不变。
数据只用原512训练行。每seed遍历所有512×10个token上下文，无随机抽样或标签加权；label不参与拟合。
这些上下文由真实旧draft和image_refiner返回，不读取旧全树oracle或用保存reward免费构造live策略。拟合forward与解析运算全计费。
target仅进入离线拟合，不传入row_ops、actor或定向路径；新旧真实路径见证完整后才解label用于离线验收。
对每坐标j，w=1+3*target_j，ell=F64(log(clip(target))-log1p(-clip(target)))，clip固定[2^-10,1-2^-10]。
w与ell和返回logit z均以其实际二进制值转Fraction；w为精确1+3*target，不冒称等于原F64加权像素目标的每步舍入。
A_j=sum w，B_j=sum w*(z-ell)；定义替代目标 sum w*(z+d-ell)^2 + RIDGE*sum A_j*d_j²，RIDGE=1。
解析box解 d_j=clip(-B_j/((1+RIDGE)*A_j),[-1/16,1/16])。这是一个固定替代目标，无超参数搜索。
转换为实际新F64 bias后，若实际步超box最多一次nextafter朝原值，再精确核实际步的box和替代目标差<=0；不修改超限后的范围、不尝试第二提案。
该数学下降只针对冻结旧z加实际bias步的替代目标；F.linear、相加、sigmoid及未来概率变化仍需完整实际端点验证。
拟合每seed固定512行、5120上下文、327680 residual terms、32768 log与32768 log1p调用、64 bias rounding；nextafter实际单列且<=64。
每seed只有一个64维候选；零步/未改善是可报告结果，不自动改变半径/ridge/数据或重提案。
BiasEdit在inference_mode下切换baseline/candidate；每次完整核其他参数、buffer和实际F64 bias，最终恢复完整原身份。
权重角色复制次数与真实训练提案数分开记录；optimizer_steps=0不表示没有解析训练。仅恢复模型参数，不抹去失败/拒绝记录。
训练候选保存全部64项A/B/解析步/实际步/精确替代目标差及实际forward/CPU/IO费用。
接受门固定逐seed mean quality>=baseline、mean weighted pixel error<=baseline、配对条件净CE增益严格区间下界>0以及完成/预算/身份通过；全逐行负项不删除。
这三个验收量不可由替代目标改进推出；旧V3 LB不得用于新权重。
共享bias会改变I/TI图片，且image_i经post-I actor与IT文本refiner改变完整q+律。参数冻结不等于策略概率冻结。
旧512与已评价MNIST10k均已曝光；现有绑定无可确认新holdout，因此本轮只标训练域功能/质量资格，不声明泛化。
当前仅源码/协议；AST允许，拟合、模型、endpoint和新科学运行均尚未执行。完整入口和实际冻结经root审阅发布后使用唯一请求。
