# R10 唯一保存算术协议

状态：源码冻结前的完整事前合同，尚未执行本后处理。数学依据为同目录 THEORY_ZH.md，固定提交 d04b204482cefe0501134a0d451a0a4bd18220f1。逻辑请求 hcsn-ctmc-local-time-r10-20261231-v1。

## 1. 完整输入与对象

唯一输入是已发布 R9 原件 RESULTS.json，固定提交 4d0342144d8d71ad8cb6297bd6fbb5cbb369b5f1，路径 tools/hcsn/ctmc_signed_refined_bound_20261231_r9/results_v1/raw/science/RESULTS.json，4,624,366 字节，SHA256 a56cefea86d7c21bb3e9d45b73f08982b003c2cb1b17b8c2c9730c0a542b746f，UUID 8e74fdd6-8eae-4e2d-8980-3dddb5b58ebc。实际文件路径由包装器提供，不接受摘要或截取输入。完整字节、原来源 manifest、两项历史输入、完整466次 jet、1536项有号输出和全部局部完成记录均须通过；原全局 acceptance=false 是合法且必须保留的事实。

仍为三个原 coarse 空间 CTMC、两固定初态和128个原闭时间格，共768通道格。q=1/2，T=6/5，Omega=4096，Lambda=256，delta=1/8，三 mu 为 -1/5、0、1/5，物理 reset/refractory 和初态不变。原门精确为1/50。原 R9 四通道通过、两个负漂移通道拒绝，不能回写成原执行通过。

## 2. 精确算法

所有保存端点使用标准库 Fraction 精确解析；JSON拒绝重复键及非有限常量，数学端点拒绝 float、bool、complex。每个有理数的分子、分母位数上限65536，仅用于固定输入防失控，不裁剪数值。运算本身为整数/有理数。

每通道先检查 S0_exact>0、原 middle_integral 上端>0、原 middle_value_fee 下端>0。以 Q192 向下舍入它们的商得到 L_T，仍须严格正。将原 quadratic 上端除 L_T 后向上舍入，作为局部乘数；S0*(1277/1280)保持精确。

逐格将中心 frequency_value_remainder 上端除上述精确分母，向上舍入得 U_j。三候选费用依次为 U_j 乘二次项乘数、U_j 乘中频积分上端、U_j 乘高频积分上端再加原 upper_escape 上端；乘法/加法均向上到 Q192。出口费用不缩放、不重算。每项与对应原上界取 min；原中心绝对值、中心频率余项、完整时间一次项原样保留。最终六项之和向上 Q192 后与1/50精确比较。保留每格原全记录、候选新费用、选取费用、实际总上界和原/新判断。

3*2*128 全部完成且全部通过、完整输入与科学源前后字节相同、所有计数和预算满足，才能令新 acceptance=true。若充分界拒绝，继续完成其余固定格并保留整个面板，不缩短成成功子集。异常/预算失败则保存已挂载前缀，不能补跑、夹零、换常数或增加中心。

## 3. 固定操作预算

成功的高层请求数精确为：input_read=2、source_manifest_read=2、source_file_read=6、row_admission=3、channel_preparation=6、cell=768、exact_product=6、ratio_down=6、ratio_up=774、product_up=2304、sum_up=1536、minimum=2304。exact_parse 上限100000，fsynced snapshot 上限128。每类分别记录 started/completed/failed；高层 row/channel/cell 有逐次事件、耗时及错误，原语有逐类计数和所有失败记录。不把未开始操作算作完成。

新 exp/trig/变换jet/新时间中心/ODE/金融求值/Gaussian参考/CTMC轨迹全部为0；不导入R9或旧核，只读取保存原件。对固定输入的读取、解析、SHA、纯有理数运算及最终保存仍是实际有成本的新执行，独立记账。原R9的466jet和71.95031957898755秒保留为历史成本，不并入本轮当作免费计算。

## 4. 时间与保存

科学主体计时从 Budget 创建开始，包含预读/身份、768格、阶段保存及全部输入/源后读；硬门15秒。最终 RESULTS 编码/写入和执行收据单独计入 entrypoint 及完整包装时间，不伪装在主体15秒内。包装合同再给25秒从入口到归档的截止和实际单CPU/内存门，须在运行前独立冻结并审阅。外层H监督另列，不声称整个服务只有本进程内存。

先挂载 row/channel/cell、候选和事件，再进行下一操作；源/输入后读的异常单列。每阶段和每16格 fsync 写 PROGRESS.json。普通异常和预算拒绝尝试保存完整现有 RESULTS；OS强杀只能确认已落盘前缀，之后RAM数组状态可能未知。不得把超时、缺文件或exit0单独当作科学接受。

完整源3文件（localize_saved.py、THEORY_ZH.md、PROTOCOL_ZH.md）的SHA/字节在 SOURCE_MANIFEST.json列明；包装须在 runpy/import前核定固定manifest和源，再由主体前后复核。最终归档包含完整输入、源、执行/资源收据、全部结果和stdout/stderr；采集/归档时间不隐藏。UNKNOWN只恢复本请求身份；新科学或补跑必须另有明确合同，不复用该唯一键。

## 5. 结论边界

新结果最多给同一理想空间CTMC、三漂移/两固定初态、原[0,6/5]上的充分误差界。没有新增全状态量词；不解除已证明角点反例，不给原F64实现任意时间统一数值误差，不声称移动边界、金融场瞬态、训练或语义知识编辑已闭合。未运行时只报告事前合同和静审。
