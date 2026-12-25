# 三个已完成端点的只读像素分解入口

本包是新 SOURCE ONLY 入口；没有执行有限例、读取/解压科学 NPZ 或运行分解。实际资格、实际诊断结果和本包 H 都仍为 null。原四数学/数组核心及其九件清单逐字保持。所有实际 H、Git 发布和运行授权均由 Root 完成。

## 1. 固定目标与来源

只消费纯内点原试验已选择的 7103/k2、8207/k3、9301/k2，各 512 个训练 ID；96 坐标依次是 image_refiner.2.bias 的 64 维和 image_refiner.0.bias 的 32 维。r=1/16、η=5、ε=1/512 和原选择不变。新运行不评价剩余 14 槽，也不读取正在运行的后继实验。

原物理 H 固定为 1a2aa6f7b4c-d253-2154c，request_digest=d5cf86d33ed6ebd058cdf4d0da01006ac7daece261d513e2098adb0e54eca0ea。它是已经闭合的来源，不是本包新运行授权。入口要求八键公开投影、整数 exit 0、完整/持久/终态及双 EOF；Root 提供真实回执，不填不存在的 Git 子进程退出码。

原 parent、driver、inner RESULT、SEARCH、完整 483 成员 MF、110 源 freeze、E96 完整 RESULT/MF、三组原 SLOT/SUMMARY/TRIAL/DECISION、三组参考 NPZ、48 个完整原 ARRAYS 卷及原 f32 目标共同绑定。原 72 输入保持；INPUT_OVERLAY 只明确补入原 inner RESULT，成为 73 输入。两个计划都在本包源首末身份内，不覆盖旧计划。

原 source publication 为 757659c1f3e59f327817f573dc57ba526b54180d。父与 driver 的整身份相等；原 freeze 109 项加自身为 110 项；原前后输入、数组身份相等。三个 STEP600 的全部 21 角色、同一 W 和 E96 来源必须相等。新入口只复核这些已保存事实，不重新求参考梯度。

## 2. 实际步与像素梯度

每个坐标使用最终 old_proposed_bias_hex/new_proposed_bias_hex，减去原 old/new_original_bias_hex。不能使用 inward 调整之前的 rounded_bias_hex。所得精确有理位移须逐项等于保存的 actual_steps；实际 ∞ 范数、radius=2^(-4-k) 和 scale=2^-k 同时复核。原字节与 STEP600 角色 SHA、候选字节与两 candidate SHA 相接。

参考读取完整 ids/gradients 成员，梯度唯一取 gradients[x,2,:] 的 96 个原 F64 字。索引 2 是已发表 E96 图的 pixel_error 导数；不是 root 或 quality 梯度。入口重建实际 s 后只做 a_pixel,x·s，不新增 AD。

每个原数组卷的完整 64 项 ZIP 目录保持，选择 58 个原成员。两端全部 320 联合分子从原计数重建并对齐保存的四 limb；原配对 frozen_upstream、固定叶布局、相同 I/IT 保存像素分数均重新核。保留 110 个真实 I/TI 图像，不假定批次形状相同就逐字相同。

## 3. 分解和可支持结论

每个输入只执行一次原 decompose 和一次 Fold.add；每 seed 只执行一次 Fold.finish。输出精确的实际像素差、图像空间 L、非负 Q、Rscore、参考 a·s 及 X=L−a·s，并核实际差−a·s=X+Q+Rscore。I 与 TI 的 L/Q 分别保存。

不同输入的非 dyadic 分量在该输入完整精确构造后投影到 160-bit 向外网格，再求均值和全部 512 个同权重 ε 顶点；实际像素差和参考点积的 dyadic 均值/顶点另外精确保留。每个参考像素顶点必须落在原 word 的 hard_bounds[512+x] 中。

原完整均值 pixel_error 必须与原 SUMMARY 相等。新结果 passed 只表示诊断完整、所有恒等式/来源门完成；不表示像素硬门通过，不产生新的政策接受。相同顶点的分量可相加；不同分量各自最坏顶点不可拼成一个“精确最坏分解”。

Q 是图像输出坐标中的平方项，不能称为参数空间 Hessian 余项。X 含参考梯度至真实输出线性项之间尚未分离的差距；Rscore 明确是保存评分相对精确图像式的差。参数曲率、AD 误差、未知桥常数保持 null，不能由两端数据给出唯一归因。

## 4. 原历史状态和新阶段

来源核保留原十个已运行 trial 的 k-major 顺序：三个已选五门通过，七个 cheap_rejected 的两项 CE 门仍为 None；十四个首过之后的槽仍 not_run_after_first_accept。新诊断不补算这些 CE，也不把未运行槽改为失败或成功。

qualification 模式只运行 ORACLE_PLAN 的 18 个固定合成例，预期 11 返回、7 精确指定拒绝。每例 DUT 与手算 oracle 各一个 Work，所有 36 实例逐项记录；预期拒绝不能吞掉 checkpoint 的真实全局超时/总预算错误。目标原 NPY 头的合成解析属于这次资格，不能冒充真实 NPZ/模型门。

actual 模式必须先消费同一 SOURCE_MANIFEST 的实际 qualification RESULT、真实 H0 八键回执、18/11/7 计数和源/运行库首末相等。之后才打开 73 个固定科学输入。资格没有打开它们，也没有替代实际来源核。

## 5. 运行闭包、首错与库存

入口只使用系统 /usr/bin/python3.14 的固定字节与既有 158 文件 stdlib profile；-I -S -B、版本 3.14.4、明确 sys.path、独立 pycache 前缀且目录不存在。Book、Reads、JSON/gzip-only Output、runtime guard 全部复用已固定原字节。没有 NumPy、Torch、模型或数值 LP 导入。

源码根据自身清单和 DEPENDENCIES 的明确业务路径首末完整 SHA；只允许这些固定 .py 路径被加载。这个门不声称枚举整个源目录，也不读取 H 自动控制侧件。运行时实际模块路径及两次 maps 均限制在固定闭包。

进入新独占输出目录后，普通格式 need、IO、close、deadline 与 Work 预算错误都由 primary_failure 保留首次异常；cleanup_failures 单列。Work.first_failure 只覆盖数学预算内部，不能代替入口首错。已开始但未结束的行/seed、所有 Work attempted/returned、读取和写入账均保留。

最终期限错误先锁存并在仍可写时保存失败 RESULT，然后真实非零；不会继续算法。若连 RESULT 保存都失败，stdout 回报首错、保存错和紧凑完整 Work/字节总账，目录中的已有原件保留。准入前尚未获得合法输出权限的失败只由真实 H/stderr 留证，不伪造 RESULT。

成功后实际完整库存须为 qualification 8 件或 actual 13 件，含 RESULT/MANIFEST；所有最后哈希的元数据等于原写入 pin。任何后置失败写 TERMINAL_ERROR（若可写）并非零，早先 passed 字段不能代替最终 H。最后 stdout flush 之后仍核 final deadline；真实终态/双 EOF 由 Root 独立收取。

## 6. 结果字段

资格结果保存 18 个预声明 oracle、实际返回/拒绝、每例 DUT/oracle Work；actual 保存三份完整 512 行 ROWS.jsonl.gz 与三份 DIAGNOSTIC.json。RESULT 保存源/运行库前后、73 输入已读/未读、所有登记费用、首错/cleanup、阶段和范围。新实际数值在当前源中一律没有填值。

不能用资格成功宣称新物理端点成功，也不能把本诊断的费用抹入原模型实验。原不利结果、七次 cheap 拒绝和十四个未知槽保持。
