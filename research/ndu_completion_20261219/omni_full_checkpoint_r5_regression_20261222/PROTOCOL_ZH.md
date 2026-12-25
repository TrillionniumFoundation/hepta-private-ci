# R5 原生版本合同修复有限回归

这是预声明 SOURCE ONLY：固定源码发布及精确回读前不执行。没有新增模型案例、权重下载、Torch/CUDA/native import 或 GPU 分配。

1. 所核修改仅把 nvidia-nvjitlink 的误写精确门改为官方 cuda-toolkit 13.0.3.0 METADATA 的 >=13.0.88,<14；其余 CORE 精确版本与原 CUDA-bindings 13.x 三段规则不变。
2. nvjitlink 接受不含前导零的点分ASCII非负整数 release，长度最多64字符；用整数元组比较并补足三段。预发布、开发、本地版本等后缀仍拒绝，不宣称实现完整 PEP 440。该语法是上述官方区间的保守子集，不按 R4 未保存的实际版本挑选。
3. 固定21个纯版本案例：nvjitlink十六个（5接受/11拒绝，含Unicode尾位13.0.8٨）、cublas两个（1/1）、cuda-bindings三个（1/2）。明确下界13.0.88接受、上界14拒绝、trailing-zero release13.0.88.0接受。
4. 固定四个18项元数据夹具：全合法、nvjitlink低于区间、缺失、snapshot后版本变化。每例必须先完整持久保存18项，错误类别精确匹配；失败时stub distribution消费次数0。合法例18次stub消费不是HTTP或native执行。
5. 总25例，计划8接受/17拒绝；每例完整记录，任意错即失败，不增删案例或调区间重跑。检查新fresh -I -S -B -X空缓存、20源+freeze完整字节集合，首末相同。
6. 用ROG已有标准库解释器执行一次，H supervisor最多60秒，真实H终态和双EOF必须收回；打印passed/计划exit不能代替真实退出。没有外部科学子进程、没有Torch import、没有wheel下载。
7. R4正常release、14例回归和R4失败原件不变。R5正式完整模型调用沿原T4/3,600秒/128MiB/四请求合同，需本回归真实0及发布/来源门通过后才开始唯一新版本。
