# 固定原方向的精确 PSD 射线与实际字格接口

状态：source only；未导入、执行新资格、解码新 T 数值流或形成实际候选。本包没有新 H 请求。原三个 seed、512 个训练 ID、96 坐标、r=1/16、eta=5、epsilon=1/512、八个 k=0,...,7 保持；没有使用外部集选方向。

## 1. 实际可复用的数据

原 numeric actual 74e1f5fefccdaffb814aba432af14029e021362d 的三个 S{seed}_interior_proposal.json 已逐字读取并匹配原 SHA。它们是原 strict_interior 的 point_hex，不是 primary，也不再调用数值 LP。原纯内点 producer 把 primary=None 送给同一个精确 checker；其成功结果 selection=interior_certified_only、alpha=0、一次完整 scan。这里的旧 alpha=0 表示“全部选择 interior”，和本文射线缩放 alpha 是两个不同量。

原 VERTEX_ROWS.jsonl.gz 每 seed 保存 2049 行：uniform-root objective 一行，然后 negative_quality、pixel、MAC 各512行，最后512个 root 严格改善行。pixel 是 H[512:1024]，不是根或负质量行。原数据计划、完整来源与旧64身份门仍应由原 lineage/reader 运行，不从本包的接口字段推断来源认证。

实际数据全部仍属原训练域。三份矩阵 gzip 的准确路径/pin 在 INPUT_AVAILABILITY.json；本轮只读了已发布计划/MF及三个原 proposal，没有重新打开 gzip，也未重新检查故障期间的 ROG 可用性。原96字使用三份 ORIGINAL_WORDS，保持 STEP600/两角色/其余19角色来源门。

T 使用刚交付的 producer，完整交付索引 blob f0e296540eebb1e1012fbbc2731b787c0d05861e。这里只消费每 seed 的 S{seed}_T_VERTICES.jsonl.gz：512个同权重顶点，顺序、ID、grid160、96顺序、非负系数逐项核对。T 已由 Root 实际完成：H1a2ab769dea-d253-23084、exit0、完整持久终态及双EOF。实际 MF1894B/5cd41a45834f0435ae5544b837b0f880ad77c38c30a84ffad2796cc13c4e0de5、RESULT533139B/8771bfeef52804d0b3ac61d2e0baed621e35d725756be28a9c9e530adb328ba0；本代理已全文/SHA读完11份JSON，source/runtime首末字节相等，未打开六份gzip。各流真实pin列入 INPUT_AVAILABILITY.json，H终态依Root回执；薄入口仍须完整消费固定原件和H投影，不能拿摘要或源blob替代实际来源门。该成功是T生产事实，射线/字值/端点尚未执行。

## 2. 名义问题及精确选择

记保存的像素参考行为 hat a_i，T_i 为非负对角上包。固定 z0 后重新独立检查全部2048行和 g：H z0<=0、每个 R_j z0>0、g z0>0、||z0||inf<=1。用原有160bit外包检查前三个符号；正下端仍是精确 dot 的下界。

令 l_i=hat a_i z0，q_i=z0^T T_i z0。新整数内核精确计算这512对，不以旧外包中点代替 l_i。r=1/16，因此
    alpha_cap=min(1, min_{q_i>0} -32*l_i/q_i),
    alpha=floor(2^20*alpha_cap)/2^20.
全部正 q 的 l 必须非正；q=0 不限制缩放。q>0 且 l=0 给 cap=0。程序分开报告 positive_nominal_ray、no_positive_nominal_ray、positive_ray_below_fixed_alpha_grid，后两类都不能形成非零更新。

对正 alpha，z=alpha*z0，保持全部原齐次行和盒；不能重新归一为单位无穷范数。每个 t_k=2^-k 的理想步满足
    hat a_i(t_k*r*z)+(t_k*r)^2*z^T T_i*z/2 <= 0.
这是原射线定理的直接代入。uniform_root_lower=alpha*(原160bit g·z0下端) 是方向目标的正下界，不是实际端点 CE。全半径的512个精确值和原2049个外包均应独立保存，构造/验证各2561条。

## 3. 为什么可以避免旧字典的分母膨胀

pixel 原逐输入导数是保存 binary64 的精确比值；构造均值和污染顶点只作加法、整数乘法及除512，仍为二进有理数。接口还显式拒绝非dyadic或分子/分母超过4096bit的 pixel 系数，而非静默假设。根行和MAC行可以非dyadic，仍用原160bit全行外包，不作512项异分母累加。

设 pixel 公共指数 E<=4095、方向公共指数 F<=1074。各 pixel 系数转到分母2^E后的有符号整数绝对值<2^8191；方向整数绝对值<=2^F。96项点积的分子绝对值<2^9272，分母位数<=5170。T网格整数<2^2220，故 q 分子<2^4375、分母位数<=2309。cap比较所返回的分子/分母<11600bit，乘固定2^20后<11700bit；代码仍用原32768bit返回门，超限为 incomplete。

alpha 分母指数<=20，z 的分母指数<=1094，恰保持旧 word profile 的1095bit分母门。实际两个binary64字之差的分母指数<=1074；半径门后 |s_j|<=1/16。新实际点积+半二次项返回值<10000bit。原根预测沿已有4096bit系数、16384bit公共分母门，沿用其<22000bit证明。未把 Fraction 内部暂态乘数、GCD时间或分配数混作已登记返回位数。

## 4. 实际96字而非理想点

ray_words 先使用原 checked z0 和 ORIGINAL_WORDS 走旧 inputs；不把缩放点冒充旧 H 已验证的 point。它另核 z=alpha*z0，随后逐字调用未改 build_words/metrics：精确目标一次 RN-even，越过原槽半径时至多一次 inward nextafter；保存后验证独立检查最近偶数和实际 proposed 字。

实际 s=proposed-original 逐坐标精确重建，原 t_k*r 盒门不变。先重新检查原2048行及精确 p=g·s、p/4，再对全部512顶点精确计算 hat a_i·s+s^T T_i s/2。这里直接使用实际 s，不再次扣同一 a·(s-s*)。新外层 qualified 要求旧 reference_slot.qualified 和全部512个二次值<=0；只满足新二次式或只满足旧一阶式都不够。

新外层 schema 是 nominal-PSD-ray.word.v1；reference_slot 保持原 word-slot schema。未来 endpoint caller 必须显式消费该外层新资格，不能仅取内层 qualified。无资格/外包未决/全部舍入为零都不算严格改善。原五门加同权重四鲁棒门仍需真实 forward；本包 actual_nine_gates_evaluated=false。

## 5. T 对角投影的精确范围

T 点态每系数向上160bit网格，顶点再向上一次，保非负对角 PSD 顺序。每系数超额<2*2^-160，因此任意非零 s 的额外二次宽度严格小于2*2^-160*sum(s_j^2)；s=0时两边同零，统一写法是<=。该投影误差不等于模型曲率、AD误差或机器有限差误差；使用上包 T 已包含这项。

## 6. 理想梯度与保存 reference 的缺口

PSD 原证明的 a_i 是指定实数 sigmoid/tanh 扩展的梯度。本实现的 hat a_i 来自原浮点、批形、归一化图的 AD 返回值；不能将二者相等填成已证事实。原像素分解 X 仅是一个已观测位移上的差，不能从两个端点估计全向量梯度误差上界。

已有全段绝对导数界给 |a_dj|<=b_j/2、|a_uk|<=sum_j b_j|W_jk|/2。因 T_dj=(5/8)b_j(1+sum_k|W_jk|)，可计算的粗界是
    ||a_i-hat a_i||_1 <= delta_bar_i
      := ||hat a_i||_1+(4/5)*sum_{j<64} T_upper[i,j].
同权重顶点因权重非负而保持此界。它只用原行与新 T，不需要新 J/AD。

固定贡献在两端抵消、同一完整可变像素部分的实际与理想值都在[0,M_i]时，增量差绝对值<=2M_i。M_x 是 T_ROWS 的 image_mass_numerator_hex / 2^208，顶点为(511*sum_x M_x+512*M_i)/512^2；它覆盖全部I/TI可变项，不是单叶界。实际范围还依赖原 scorer 的0<=error<=1准入，不能对失败的任意机器返回扩大使用。

这两个粗包络虽有效，却不能给实用正步证书：设 c_i=(4/5)sum_{j<64} T_upper[i,j]，则任意 s 有
    hat a_i·s+delta_bar_i||s||inf >= c_i||s||inf.
当 M_i>0 时 c_i>0；再加非负平方项和B_i>=0，所有非零 s 都被这一粗充分式排除。这不是证明真实问题无解，而是证明该粗桥不足。若再用B_i=2M_i，零步也被该充分式排除；保持原参数须作为独立恒等动作。

因此生产输出保留 delta=null、machine_difference_bound=null。细化必须认证同一完整理想梯度与保存 AD 系数的差，以及同一局部段/字格内的机器增量误差；未知项不设零，不从已失败方向的残差下界冒充上界。

## 7. 工作与失败边界

新 Account 注册至多64个独立 Work，每次操作先计 attempted、成功后计 returned。原32768bit返回拒绝不计成成功返回；普通格式错误、迭代/EOF错误、checkpoint异常保存到 observation。Account 的 first_account_cap_failure 仅指全局计数帽，不替代普通 first_error。每个失败 Work 都留在登记表，不仅累计成功 API。

全新 ray/T/word Work 的固定硬帽：registered scalar60,000,000；新 iop整数操作16,000,000；整数检查40,000,000；Fraction检查100,000,000。继承 Bounds 的term_products/shift/divmod另有累计字段，不把新 iop帽冒充所有整数工作或CPU/GCD成本。原矩阵准备、原pure checker和旧来源核算另保留实际账。

拟每seed两个 T准备、一个 ray构造+一个独立ray验证，以及8 form+8 verify：共60个新Work。保守每ray<1,000,000 registered scalar、250,000新整数操作、700,000整数检查、1,500,000 Fraction检查；每word同界；每T准备49,152整数检查。总分别<54M、13.5M、38.1M、81M，低于各帽。它们是调用上界，不是预填实际工作。

尚未封运行入口，不能直接沿用旧 WordCalls 的57 API/1MiB单文件门或旧12流门。本包要求后继显式新增ray角色、保存读回和完整费用，不重命名旧资格为新程序通过。若选择最薄复用旧57 API加6ray API，计划上限63API、16解压流；完整来源/读写/输出库存/期限仍由后继固定入口给有限上界，不能仅凭本核心派发。

## 8. 24个有限合成 oracle

ray_oracles.execute 仅需 checkpoint 和新 state。固定24例=14返回/10指定拒绝，28个新Work；没有真实输入、模型或任何LP。资格 Account 收窄为 scalar20,000、iop20,000、integer_checks250,000、fraction_checks100,000，且不能大于生产帽。所有未执行例初始 not_run；只有完全相符的指定标签才接纳为预期拒绝，前后全局 checkpoint 不在预期异常处理内。

R01–R08 手算 cap/向下网格：1、1、0、1/2、3/4、1/3→349525/2^20、2^-21→0、两处1/2并列；R09–R12 分别拒负q、正l、缺行和非Fraction。B01接纳4096bit dyadic点积；B02拒4097bit；B03拒1/3系数；B04让两个已合规16385bit因子经实际mul产生32769bit结果，核 attempted=1/returned=0，而非直接调用checked伪覆盖。

T01完整512×96零对角；T02最后一个ID错误；T03第一个2221bit系数字符串超限；T04第513行拒绝。W01偶数半ULP回1；W02奇数半ULP进偶数邻字；W03原半径上界回写一次向内；W04微小正步下溢成+0。每个word例独立形成/nearest验证，95个零方向原-0位保留。它们不覆盖来源H、完整真实矩阵或新外层端点调度。

## 9. 最小后继顺序

先由Root核本包和实际T闭合包；继而冻结同158-file stdlib/原 bounded reader 的最薄后继，明确 source/输入首末、完整实际 H、所有Work和失败输出。仅在24例及真实 saved-data阶段完整闭合后，才能为正射线的实际字格合格槽接原 endpoint owner。若alpha=0或无字格合格槽，则该seed保持未形成候选；不给未运行槽填失败/通过，也不变更旧实验记录。
