# 条件信用训练：固定三 fit 合同

## 已固定的科学对象

只训练 7103、8207、9301 三个种子，每个 600 步、batch32、K4，共 1800 更新和 230400 条真实 selected paths。固定 `iid_grid` 与 `midpoint_q_integrand`、beta=5、零额外 score baseline；原联合质量、5e−6 部署 MAC 费用及独立 critic 部分梯度不变。三组 Adam 学习率保持 1e−4、3e−4、1e−3，foreach/fused均False。没有新种子或新holdout。

V2资格的24案例、528张量梯度比较和实际上游0是前置条件。训练读取其全部manifest、实际Popen.wait/ECHILD与固定工具terminal，不重跑资格。19科学源与5原NPZ逐字保持；新增训练模块及旧endpoint/helper源单独冻结。环境仍为固定Python3.14.4、Torch2.14.0+cpu、NumPy2.3.5，CPU单线程。外层必须在import科学模块前核完整freeze。

`midpoint_q_integrand`保持声明共享核条件下原p-score估计器的q加权均值；它不是q目标的梯度，亦未纠正理想P偏差。不同batch/GEMM的实际F64舍入只由已做有限容差资格支持，不能宣称任意训练参数上的逐位恒等。

## 预算与唯一端点

主比较预算是旧同seed `iid_zero` 已保存600步 generator+actor+critic forward MAC：7103为298757024，8207为297792896，9301为299500256。启动前核旧RESULT、600条updates、初始NPZ与原manifest并独立求和。全部22参数、buffers、完整batch schedule、独立sampling和global Torch RNG及空Adam初态必须和旧同seed初值数组相等。

每步先完成真实selected和correct-token continuation forward，再得精确费用。第一次累计费用越过固定预算时，在backward/optimizer前保存前一闭合参数、Adam、batch游标及本步抽样前RNG。该跨界forward已经支付，单独记录；不能声称整个研究run被预算截断。继续全部600步，matched端点只由费用决定，没有看质量挑checkpoint。若不越界则matched为600；若第一步越界则matched为初值。

每个seed只诊断matched和600两个端点；相同则仅诊断一次。沿用原同512训练输入评价器；初始指标仅在初值完整匹配后复用旧记录。完整树只用于端点评价，更新进入tree/action_probabilities即失败。匹配前缀对旧IID600是主比较；新600对旧600是同更新数、不同实际计算的次比较。

## 完整费用与状态

原部署费用沿真实路线记入return。反事实训练额外actor288+image4928=5216 MAC/实际T前缀；额外成本进入训练账本，不加回部署loss暗换目标。critic按每步32×4128另计。每步保存Work返回/尝试、T前缀/正确TI/正确反事实正权重/正p零q、22梯度最大绝对值及补零名、22个共同Adam时钟。未访问参数的None梯度显式补零并执行同一Adam时间步，不省略其moment更新。

采样表、真实选择、selected forward、critic forward、credit forward、backward、梯度检查、optimizer、checkpoint、序列化、日志、完整loop wall/CPU分别记录。backward MAC未知；旧新run不是同时吞吐实验，不据MAC单独声称训练提速。

最坏训练forward上界为每步32×(5792+4×8704+4×5216+4128)=2099200 MAC，三fit共3778560000。最多六个端点每个generator/actor661946368、critic2113536 MAC，按实际调用另计，不混入预算前缀；没有额外full-tree优化步骤。

保存初态、matched、600参数与Adam/采样/global RNG；每条selected路径的格点cells、完整leaf/route/token/return/logp及反事实分支权重、费用和核cellcounts保留。失败保留首次异常、已闭合日志、可取得的参数/梯度/状态与partial Work；函数尚未返回的内部局部值可能不可取得，不承诺任意失败都有完整路径。

## 报告边界

逐seed列stochastic CE0/CE5、greedy CE0/CE5、联合quality、critic gap全部差值，含负值；四image参数的非零梯度步数与最终字节变化独立于“有TI”路线计数。不能把不更新说成一般收敛，不能用图像参数块的局部方差×成本代替全参数方差或训练效果。全部新源静态审阅、冻结、Git精确回读后按唯一固定请求执行；不更改已完成九fit或V1失败/独立诊断/V2资格。
