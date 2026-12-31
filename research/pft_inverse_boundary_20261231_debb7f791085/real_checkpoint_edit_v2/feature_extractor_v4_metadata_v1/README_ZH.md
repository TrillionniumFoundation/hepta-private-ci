# V4 实际 runtime metadata 与独立预检查已完成

本次在原隔离 runtime 中实际运行标准库版本核验，并执行原冻结 V4 的独立 --validate-only。进程 exit0，实际 Python3.12.3，全部40个 installed distributions、版本与集合 SHA 已冻结；完整清单见 RUNTIME_VERSIONS.json。集合 SHA887c219eaf491852de27fd4600373a6685feadcf501d6be324d761a79bb3a8dc。

V4 原源码 SHA89bd10fda697a37b046c3345b9e2fa1ac7afc94bae3feceec674a26eab2b8077未变；qualifier SHA244be2286609f173f8d08ff4f08f5f066728155a022eeeaf1bc7f438499d9464。实际调用 verify_runtime_versions 后生成新的私有 plan，source/data/parent/base 与原计划保持绑定，新 plan SHA8efeab10dc724186d7527236df7269bf4a90b8a6e6fa4f38aefc77b37df618e1。

独立子进程运行真实 --validate-only，terminal 状态 METADATA_VALIDATED_MODEL_NOT_EXECUTED、SHA aae527941a38a56a986e30565eb7ea6d32cf4c4385f0492173349b0ee24adb5a；六项 attempted/returned/validated load/forward 计数全部0。父和子进程均观察到 NumPy/Torch 未导入。已保存40包版本和 Python patch；这不等同于每个已安装 binary 的字节来源核验。

新 stage、计划、输出与 receipt identity 独立。metadata-only 没有创建科学 admission receipt，也没有测试新的 same-PID/cgroup/flock 准入；full_base_payload_verified=false。后续科学运行仍需新的实际 receipt 和原资源/锁门。本结果不是 V4 全科学运行资格，不重跑 V3 的98次 forward，不改 V4 三项历史故障注入结果。

实测一线程、AS512MiB、CPU30秒、外部wall60秒，子进程timeout40秒。父CPU0.117789622秒、子CPU0.102889秒、wall0.2359181599749718秒、父RSS26,382,336B。没有模型加载、forward或生产修改。

早期上传超时与 tunnel 断连历史保留，不将其当作文件不存在。重连后实际 file_info 确认两个目标均不存在，才 create-only 写入，再用原固定幂等 key 启动一次。成功后的资格回执、版本清单、新plan、terminal 已分别有界下载；四文件字节数、EOF、块 SHA 与相互绑定再次核对。旧失败回执保留在私有历史。
