# R3 实际两目标臂：登记评分相同，媒体并非全部相同

四个候选的原始资格都已独立复现。probe00沿用既有39124131c8588af3d24547328e593a036267138c；本次完整恢复probe1/2/3的10原件并运行冻结v2接收器，输出逐字等于e22f2777c3d6ad84dc293ebbf00dc9f55b297da1、732a739cc5a674b15345986ca9a5ba2ae0d91d75、866ee55cc9d61887f4120c97aa5bc02f103b943e。对应152523/152536/152541检查，各456 inverse、36480比较、792 local，全部原门ACCEPT。原job reconciliation的reused=true及初始raw launch丢失范围保持，不制造初始回件。四组共40原件15497000B；本次0新H/native/模型调用。

## 完整224描述及真实质量差

| family | mean/NDU不同F32参数字 | 同媒体描述 | 不同媒体描述 | 不同audio-head F32 hash |
|---|---:|---:|---:|---:|
| adaptive_vertex：0/1 | 29077 | 221/224 | 3 | 48 |
| simultaneous_dyadic16：2/3 | 28250 | 221/224 | 3 | 48 |

adaptive的3项是context6/P12_05的audio payload6、10、14；simultaneous是context5/P16_02的同3项。它们对应负分支child STOP与两个后继terminal。其余质量逐项相同。NDU减mean的音频SSE差分别为6807、6809、6807以及2307、2313、2303，全部为劣化；质量分母是16000×65535²=68717379600000。

每对一个child public-history digest改变，但公共等价关系、8root/16child分组、24个actor F32状态与策略概率、3law的所有精确叶概率质量均相同。adaptive另有一个feedback向量改变，state/policy/pre-state/allocation仍相同；simultaneous的这些控制字段都相同。

比较的是原完整audit中224个(mode,bytes,SHA256)描述，并非宣称已独立解码其他三候选的cold媒体。不同SHA对应的原字节不可能相同；匹配描述不替代新的literal bytewise cold对比。

## 登记评分为何精确相同

真实raw reward虽有上述小差异，3价格下每组全部56叶Q32 phi都相同。3价格费用都是Q32整数步，平移费用不会消除这次取整等价。以相同Q32叶值、精确概率及公共等价类关系求原mean/NDU，数学输入完全等价；不只是区间偶然重叠。

比较器明确逐项检查2family×3价格×3law×2目标=36个登记区间全字节相同。完整assessment hash不同来自raw质量诊断字段，不能当作目标分数不同。保留四个ACCEPT和冻结原门。

## 独立未取整诊断

用同一实际叶质量、费用、概率和public分组，原有理数/local CE/80bit inverse函数体不变；只在单独诊断中以完整有理净效用代替terminal Q32。没有改任何R3源、门、结果或参数。

全部36个诊断都严格偏mean臂。原价fine64的NDU臂减mean臂：
- adaptive未取整mean：-4.885115632413211e-13；未取整NDU区间[-4.122621989472016e-13,-4.1226219894472005e-13]。
- simultaneous未取整mean：-1.6559420330926088e-13；未取整NDU区间[-1.3974304452359028e-13,-1.3974304452059175e-13]。

费用差全部精确0。提升效用精度可以识别实际小差异，但这一批识别到的方向是mean略好，不能说“提高精度就显示NDU优势”。差异远小于旧2^-32严格接纳阈值，不事后放宽门。

额外比较121486检查；原数学函数累计18172检查、1152 inverse、92160比较、2016 local。初版纯JS代码误用helper profile名implicit_cubic_q8over9索引报告NDU字段，会比较undefined；初稿/初结果保留但未交付为最终。最终显式映射且要求完整二维数组，再对全部36区间比较。科学代码未改。

## 方法推论

近共线shadow梯度、共享约束修复、媒体整数舍入和Q32效用舍入可以把不同参数压成相同登记价值。这里不是NDU训练优于mean的证据，也不证明两类全局目标一般等价。更细分辨率需在独立新协议事前固定；并列未取整诊断已经可直接由真实旧原件得到，无需再跑模型或重定义旧实验。

控制价值必须在同一完整checkpoint上比较。已登记counterfamily pool00请求d315c72d1b96577b7309813c0c4e4a18b7615179绑定真实50e0/β1/64，若其完整实际回件到达，可与probe00作同θ两规则比较。直接probe00对probe02夹杂不同权重，不是纯allocation效应。两固定规则的比较也不是全局动态最优性；逐history自由控制oracle只能给放宽上界，仍要保留shared θ可实现性、真实alias约束与adaptive-vertex强对照。

资源前置DEL已交ROOT；下一实际基础encoder任务仍需新profile/driver/完整梯度receiver，任何phi更新均须独立注册并重新过真实离散输出门。
