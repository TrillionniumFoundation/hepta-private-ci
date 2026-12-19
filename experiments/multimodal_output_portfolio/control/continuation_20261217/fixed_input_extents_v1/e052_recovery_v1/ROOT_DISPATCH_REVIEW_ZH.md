# 第 6 批实际终态与唯一 e052 恢复派发

## 根审阅与明确输入

ROOT 已全文读取恢复源 172 行、协议 50 行、独立 peer 37 行和 PROCESS/BINDING/CREATE_SOURCE 全字段；读取冻结 producer 的被调用定义。没有在主执行器 import、AST、编译或运行恢复候选。
当前读者另作 89 项原文/JSON关系检查，含 phase6 全 16 个区间、HTTP206、强 ETag、完成长度与写盘身份链接；不是再执行下载或重新哈希远端 payload。
第一次纯数据核把正常 binary_write 的字段 written 误写为 written_bytes，已按真实 API 原件修正；这次是读者字段修正，不是恢复候选变化。
完整 H 原始文本保留。JS 解析的 64 位 stat / request_fingerprint 数字不作为相等或身份依据。

phase6 原 job 1a28aaf3e9a-774e-63c3 的正常 status 原件73531859f4ee84f54880013fadbae9015a1c2c93 为 succeeded/0，完整、durable、terminal_publication_confirmed。
完整 stdout5a51485048a5fa445662ba3b334ddd9069bbbb4a 为40708 B，SHA4210e67f1fb9153e71634f8f81d90ce02b2b0866432102047edea25854543dd2。
业务 complete/0；e080–e095 共16个完整8MiB块，总134217728 B，169.71236311178654秒 wall /5.693915 CPU秒/maxRSS38400000 B。
源、helper、plan、prefix末核为真；full_model_verified/model_loaded/encoder_accepted仍false。
此前 SSH deadline 原件4e82569ce66203a3929e21953af65f56befb9994仍保留；通信失败没有被解释为该 job 失败。

## 源写入的真实调解

首个 normal create-only binary_write 返回 SSH255，不能据此判断是否落盘，原件2ae6c1c3bf4224d1c98ef32a91d6d7934267ee71保留。
正常 host-health 先 timeout d387225146442d161d5045d37e7a3b253142d573，后 recovered4e519f7771acff0511d575ccb2edcc713ad871ab。
恢复后 normal file_info 明确 FileNotFoundError（154223a293ccb492862ead25d89071990c66b09d），才再次执行相同字节的 create-only 写入。
真实成功原件a22eb6a22d7789439dff5eb2f538e8e7859512eb：10491 B，SHA d609a9a90348012d403f1e64dc832f6085949845c7f98ccb2bb29102a4c5be70。
实际 version 2050:56816714:10491:1797623978831573255:1797623978835849486；无覆盖旧文件、路径换用或权限绕过。

## 唯一新请求

在 phase6 的真实终态通过后，ROOT 直接使用冻结 PROCESS.json，stdin逐字等BINDING.json、其中failed_status逐字等原phase4 H status。
正常 process_start 新 job 1a28ac1b3ca-774e-6436，request_digest90dfdbb34d766467beb078fb23d06d8393f01ac57f06ae9383e4d1a3b81c7383，created_unix_ms1797624280010。
原始 start df12bd424715cea7324e6d55331f5198a4e99093；reused=false，launch.ok=true；此处只是已启动，尚未宣称完成。
单个e052的完整901666127..910054734区间，额外8388608 B预算；原7MiB partial从不读取、拼接或计入覆盖。
900秒外层、840秒合作检查、1GiB、CPU100%、nice5、最多一条网络请求链；不与其他仍运行的 extent phase 重叠。
原phase4仍failed/2、15个完整块及失败成本保留；新恢复是独立来源，不能改写旧回执。

## 发布范围

本提交收录已审恢复源码、冻结输入、peer、源写入完整调解记录、唯一 start、phase6实际原件和本次根核对。
DELIVERY.json保存静态交付时的历史观察；其“尚未启动/phase6未回收”字段已被本文件及真实新原件更新，不回写历史交付。
后续必须收到新 job 真实终态与完整原件，再将恢复来源显式绑定 assembler V2；没有自动重试或自动下一阶段。

## 派发后的实际恢复结果

正常 status0e94700b5fe4a28caf895e666cb533a14eb401fb 与完整stdout44f5c7f6032520c0b3594e7622169134fc03e616已由ROOT亲读；两者succeeded/0、完整durable一致。
stdout8372 B/SHA3efee3c185550d55b55d46fab4eb84da7bf0db774b33b4a49cbf99c816cfba49。单块完整206/8388608 B；盘SHA4e8dac369f41b49d75ac493ddf290b9b3b362d2ca3dcd0f840c363ccafce9a3f；23.27007376588881 wall秒/0.525893 CPU秒，maxRSS27844608 B。
原7MiB未读/未复用，原metadata末核真；只是缺块修复，模型完整组装/加载/encoder尚未完成。
该实际终态通过后，ROOT冻结并唯一启动原phase7 e096–e111：request a4f04aae8160658584c851e1fcf1233c801367fa；job1a28ac3a951-774e-6442；exactstart d1f7db1eb35b7861e496e633e7d77aad6a6d8ebc。
phase7仍原128MiB、900/840秒、1GiB/CPU100、最多两网络线程；未修改计划stdin、未增加自动串联或重试。
