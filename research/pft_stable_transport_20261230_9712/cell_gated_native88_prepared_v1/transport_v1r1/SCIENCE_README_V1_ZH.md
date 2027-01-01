# 冻结 Cell 参数场：真实 native88 源码准备 V1

仅source-only：未导入/编译/运行本包，未解码NPZ数值、查询门、分词、加载模型、前向、下载、安装或派发。Root拥有后续执行及Git ref；本包不访问历史UNKNOWN身份。

## 固定实验与真实图

单个官方CPU/F32 Pythia-14m、同checkpoint/软件/父76字段/三行W1/7776B门体。固定12原teacher、64已暴露开发保护、四条真实递归EOS。最多88次；完整positions=120+438+458+120=1136。以前1140预估不采用。实际argmax，提前EOS停止、不补调用、不强制token、不调题。

旧NativeEvaluator原字节复用。kl_protect是新64前32，kl_new32是后32，不代表重跑旧32。parent_new32/v3_new32模型stage为0。全部golden来自原件，不新增baseline模型调用。

Root frozen_cell_router.py原6919B/SHA b804c05f80f9e545ccf0e889cdf42f1219fa48cb0529993c66f0a2b0bf900d5c不改。它只收真实h[0,-1]与固定body，没有label、prompt、target、golden。固定整数Q16和12球选路，index_copy三行，再继续原50304×128完整Linear。一次请求的最后hidden为该次整块head选一个参数状态，评估最后位置；不宣称此前每位置各自门控。没有3行GEMV替代、第二body或第二head前向。

不允许已有/global forward hooks；新两个预钩子分别只读capture和固定router。只有唯一模型、串行同步caller，没有并发锁/多请求共享head。Root hook本轮全文静态读完，整数符号/域/12球/3行copy未发现接口阻断；真实whole-graph/cleanup仍待本次运行，不将源码读过当已验证native。

## 输入与后验比较

11资产全长度/SHA在数值模块和模型之前检查。缺失/失配明确失败。两原实际JSON绑定同checkpoint/三行/软件/父候选76字段、来源前后不变。原retention64的completed_negative与0/64严格保护保持原状。

计划只解码6个绑定NPZ：原native88 teacher/free各12行、retention64四个32行父候选捕获。18数组/152行；检查ZIP_STORED、文件/数组/逐行hidden/logit/call id和prefix，原父候选64hidden须字节一致。不读取别的旧NPZ，不重跑旧科学。

golden仅在本次前向后比较。新64按真实route选择原父/候选完整50304 logits。teacher/free仅有W1 golden，若route0或free走出原前缀，标记unavailable/negative，不误用错误reference。实际递归仍按真实argmax走到EOS或三步上限。

每次query/hook/call id、实际hidden SHA、head input shape/stride与copy结果相互绑定。ROUTE_EVENTS留逐返回query/hook，GATE_TRACE由finally保留完整/部分记录。硬终止/磁盘故障不承诺存在最终文件。

保护门仍为外部50301坐标逐位＋三行精确max≤1/5000＋argmax；外部不同则记录负面，不套三坐标KL界。另报全词表父字节相等与完整F64 KL；后者仅测量，不作接受门、不钳负舍入值、不称严格实数区间。

## 完成与恢复

六门为teacher单位margin、teacher选W1、开发64原保护阈值+argmax、开发64全父字节、四条EOS+margin、实际hidden与所选完整golden逐位。科学负结果可正常完成；不能重试/调半径/重构候选。

父76字段先核，四stage之后各核完整76字段，head hash必须等于已绑定父或候选，其他75字段不变。finally移除门/capture、保留部分捕获、完整复制父head并复核76字段；共6次观察。最后再核源码/模块/软件/11资产。来源、恢复、捕获或完整库存异常属于执行失败。

新64已暴露；离线选择与本次native分开。固定门是参数场架构扩展，不是同一全局线性头，不证明通用知识保持、人口泛化、HIA生产、并发隔离或foundation完成。
