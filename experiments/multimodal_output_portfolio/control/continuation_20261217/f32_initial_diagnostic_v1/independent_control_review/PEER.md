# Eight-root actual — independent saved-word review
1. 审阅唯一正常 job 1a291607c19-774e-ab21，host desktop，完整输出25件共3,645,905 B。所有原件已接至 actual_received；没有启动新远端进程、导入诊断/模型/Torch/codec或重算模型输出。
2. 正常H接收：24文件、25成功binary_read块，65536上限；续页严格沿首version，全部块SHA与完整文件SHA/size吻合。legacy_model和embeddings各一次SSH255失败完整保留，后续同文件正常读取成功。ROOT另保存的最初status超时与两次RESULT读取255仍保留，不改写历史。
3. 3,308,492 B checkpoint按ROOT明确许可，用正常file_info的完整size/SHA/version前后均相同，核已有本地copy同字后复用。不是新的全量网络下载。原完整checkpoint为677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。
4. 16文本原件已normal Git create并全文fetch相等；9二进制原件normal create均返回预期Git SHA。Git fetch_blob及Git-data GET对二进制明确拒绝UTF8解码；原拒绝保留，不声称这些raw二进制已正常Git全文下载。按ROOT收口，以正常H全字/授权SHA复用、本地全SHA和Git创建身份保全；可选base64 Git镜像没有上传。
5. 708项独立检查全部通过：25 namespace/manifest/完整身份，14输入与source/INPUT准入，checkpoint完整layout与adapter切片，8×4×768 embedding原针、32 mask原词以及源记录的调用/环境边界。
6. 将所有有限F32原词准确映射为整数 I·2^-149，128个 affine 的精确分子逐项独算 N=Σ768 IwIx+Ib·2^149；精确值N·2^-298。共98,304个整数乘积，保存128条N全字相同，实际最大分子294位（通用564位界以内）。
7. 独立RNE采用正有限F32相邻值的整数二分及精确距离/偶数tie判定，不调用提交源的位移舍入实现；含规定的exact-zero +0、非零负underflow保号及overflow阈值。全部128个独立舍入词与exact_dot_rne原件逐字一致。
8. 实际affine仅23/128词等于一次舍入精确点积，105/128不同，最大相邻浮点位序距离44。各context不同词数依次15,14,13,12,14,14,9,14。本参照不是TF.linear/BLAS模拟，也不是实际内核必须给出的结果；不能将该差异当作后端错误或统一误差界。
9. 8个保存root与旧8个train candidate原树state全部逐字相同，与failed GHA对应8根全部不同。本次还独立按两原归档身份读取对应16树，核reference_roots的原member SHA/Git/完整root词。没有仅信comparison布尔字段。
10. 当前tanh保存词与root全字相同，符合全1 mask；本peer没有重新计算tanh。旧两环境并无对应affine/tanh中间词，单次诊断不能分离其差异来源。实际dispatched kernel identity仍null，库路径不是完整二进制身份。
11. 保存trace/源接线支持32 affine entered=returned、32 tanh entered=returned、8 roots、2完整loader、0 head/policy/advance/feedback/CE/autograd/parameter-update/dev读取；ROOT no_grad修订在8个metadata中均为root false、prior true、退出恢复true。loader warning原stderr280 B照存，不能据它说root在grad=true。
12. 正常终态exit0、durable complete，stdout80 B、stderr280 B均保存。实际CPU15.128431855 s/wall22.767624701 s、峰RSS347,951,104 B；cgroup内存1GiB/CPU100000:100000，末peak432,521,216 B。memory.swap.max是max，绝非0；AS保持[-1,-1]，不伪装AS1GiB限制。
13. Python3.12.3、Torch2.14.1+cpu、1线程/interop1、nice15、affinity单CPU均按原保存记录核。precision flags只观察，无本次主动更改；旧lock不是完整backend身份。本次8初值相同不等于72节点、152头、全部媒体或完整law相同。
14. 自有reader第一次在数值核前误把ROOT errors摘要字典长度当错误数，exit1；原reader保留。唯一修正改读其count字段=2，正反原字delta保留，随后完整审阅exit0。该负记录属于审核器，原诊断源/结果没有更改或重跑。
15. 后续允许的结论限于保存字节和上述精确整数参考。没有候选接受、deployment或训练改进结论；没有model/exp/log/DP/LP/HIA调用或ref写入。

