# Root 的实际闭环与保存原件核验计划

本计划没有执行过。先完成独立源码/数学审阅；作者的AST与手推表值不算实际资格。

1. 安装normal必须真实成功，完整request/start/status/logs/INSTALL_RESULT核实际source MF、
   所有文件字节及AST数；安装器不导入solver/verifier。安装原失败必须保留，不能只取prefix成功数。
2. root复核正式90秒/256MiB请求以及当前资源和同key历史，唯一启动一次`source/run_once.py`。
   工作45/关闭15/绝对60/CPU45,55与sourcecap由实际入口执行；source包不启动H。
3. 读取完整四normal及完整stdout/stderr。必须exit0、成功终态、full/durable、未timeout/cancel/retry；
   stdout为最终receipt完整原字。任何非empty stderr保存原件，不假设“未看见”就是空。
4. 核ORIGINALS.zip全文件SHA/EOF及每个成员CRC/SHA/EOF；按ARCHIVE_REPORT核完整42成员，
   无新增、缺失、重复或路径别名。source原ZIP为其中一件，其MF及全部源须与本包相同。
5. RECORD_INDEX内必须顺序1..34，所有label对应六case各5件及两negative各2件，
   ACK的完整原json文件pin和durable字段与真实文件一致，不能只看RESULT的汇总。
6. 每个solver原返回保有162个固定face/budget状态，每条含完整rejection/candidate及已发生的
   线性输入和消元返回；其中非唯一面不是数值成功。逐字核所选witness引用与独立KKT原返回、
   对照原返回及比较核验原返回相连。这里不以“再次调用同一solver”当独立核验。
7. 最终RESULT六行准确报告四r、预算松弛、乘子、三个精确目标和两gap；Fraction原分子/分母
   保留。核120个正条件与两个预期拒绝；两负例原8条件中各一个预定false必须保留。
8. PROCESS/原源码前后/全部保存文件/index/ARCHIVE_REPORT/RECEIPT/normal全部合取。
   RESULT数学成功但归档或source-after失败不得升级为通过。所有资源计数报告实际值而非cap。

本包的独立KKT数学核验在同一次受限运行中产生；上述保存原件审阅是另一个来源/闭包层。
如根需要后续自动saved-only reader，应另封源码与normal，不能把这份计划说成已执行读回程序。
合成方程资格即使通过，也不包括J1真正joint驱动、共享事件law、codec/硬质量、模型训练或在线推理。
