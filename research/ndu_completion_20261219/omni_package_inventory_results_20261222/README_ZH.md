# Omni 包目录只读诊断：真实完成与后继范围

固定发布 b72181830c80b0b7892fefed54113ddee6744a75 的原 payload55f96b4a… 在一个明确新建、独立的 T4 资源运行一次。原 R3 已失败且旧 release 终态仍未确认；本次不重发 R3 科学、不修改旧账本。
provider job 9dd5ac4f-c241-412a-ad90-cbd911498557 实际 succeeded/0；H 1a2a124092d-d253-f7c8 实际0、完整持久输出。程序墙钟0.700250311秒，provider起止区间0.929294586秒；两者不含全部create/bind/fetch/release控制平面时间。
唯一固定三包目录实际普通文件12172，对官方表12171；missing=[]、nonregular=[]，唯一extra为torch/__init__.py.orig。installed RECORD有12265行，该备份不在其中。
备份130530B，SHA256 bd4a10ff16357ed78f45aaf4b46ce5b771fdc0e8549402206e324d0eb792c672，与完整官方wheel已核的原始torch/__init__.py字节一致。新诊断保存的备份为普通root-owned0644文件。
这解释了当前同版本镜像能出现的精确额外文件，但原R3没有保存missing/extra列表，不能把另一实例的观察追认成R3原始差异已直接证明。
本程序没有import Torch，无模型/原生ABI调用、权重下载、训练更新或provider安装树写入。它确实写了两份诊断结果，故provider_package_files_written=0只指安装树；控制平面的网络与时间仍实际发生。
四个原工件已按provider摘要和实际fetch0逐件核SHA/size，总2794488B。旧官方RECORD字节和本次installed RECORD不同来源，均保留，不把版本号或名称表等同于完整官方库验证。
正常release H 1a2a126b06a-d253-f851 实际0，phase=released，release_submit_attempts=1。原R3旧key的bound/释放失败历史保持，未用本次release冒充旧资源的终态。
R4候选仅拟允许一个固定名称的、与本轮完整官方RECORD入口完全相同的非导入备份；其余缺失/额外与官方字节错误仍拒绝，真实完整来源/ABI/四shard/READY/生成门不缩减。
本目录为已保存原件的公开投影，不含账号、session、nonce或工具capability。私有四工件及完整H请求/终态/流继续保存在ROG独立任务根；没有重跑该诊断。
