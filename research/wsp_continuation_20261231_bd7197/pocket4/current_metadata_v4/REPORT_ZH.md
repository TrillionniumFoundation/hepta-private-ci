# Pocket4 当前元数据复核（2026-12-31 22:02–22:07 EST）

最新注册候选仍是原child8fe51f…，job c216bb…；原parent76d6b1…不变。已检查已知candidate根的114个artifact metadata文件mtime，最新仍是该child。其candidate.json、parent metadata与两份小adapter的SHA及精确版本均匹配研究冻结身份；本轮没有发现新checkpoint。这不表示存在已连接的canonical serving模型。[当前快照](CURRENT_METADATA_SNAPSHOT.public.json)

训练、评估和feed服务都active/running，但控制面实际为114完成、2失败、0RUNNING、0ADMITTED，等待新成熟标签。mature/new_mature均0，pending与viable evaluation均0。当前注册状态NO_FORWARD_TRIAL，原因NO_CONTINUOUS_OPEN_WINDOW_FITS；这是注册/窗口状态，不是性能否决。canonical owner未连接、自动交易false、订单计数0。[进程绑定](RUNNING_CONTROLLER_PATH_BINDING.public.json)

训练服务实际MainPID3370的配置参数指向资源wrapper279493…json；其文件SHA b6760d…与原记录相同，明确引用原配置b1c422…json。后者SHA ffde1187…与此前一致，绑定runtime08082d…、初始parent resume-real-v3。实际原配置及其9份consumer/model/input源码均与冻结job一致。child PRICE profile8090d…、ACT profile dde97c…、独立parent比较器7b4c03…保持不变。历史父模型依旧没有自有PRICE/ACT calibration字段。[实际训练配置](LIVE_TRAINER_CONFIG_BINDING.public.json)

feed服务使用另一份配置b7ac48…，runtime为cfd9bf…。此观察只属于feed组件，不能用它替代训练配置或宣称模型版本变化。根目录没有发现所检查的字面CURRENT/current/latest文件，注册身份以新鲜controller status和实际服务配置为依据。

资源快照MemAvailable=11,845,320,704B，memory PSI full avg10/60/300均0。这里没有执行worker准入、抢heavy lease或再发科学；资源数值不能当成后续自动派发资格。643,835,514B base仅stat，精确dev/inode/size/mtime/ctime版本与前记录相同，0字节重扫，历史全SHA单列，不宣称本次重新计算。

四个有限只读H进程均真实exit0、输出完整持久、无超时或重试：discovery1a2cf32e737-13a23-6412，snapshot1a2cf34dd9e-13a23-6432，unit绑定1a2cf35dbbb-13a23-643a，live config1a2cf377ccb-13a23-6451。终态是去除nonce/传输字段的明确投影，原stdout元数据保持原字。[终态](EXTERNAL_TERMINALS.public.json)

共哈希两份小adapter19,560B，仅做字节身份，不解码权重；读取candidate metadata只输出身份/profile字段。没有打开评价rows/logits、sealed85或新标签文件，没有model/consumer/fit/参数修改/订单。文件之间不宣称原子快照，版本和观测时点均保留；大整数mtime以原stdout及version字符串为准，避免显示层JavaScript数字精度丢失。[范围](READ_ONLY_SCOPE.json)
