# 四臂训练：已定位的目录准入失败与独立后继

v1 job 1a28d2b04cf-774e-7ae6 正常 failed/exit1，未 timeout/cancel，stdout361B、stderr0。完整 parent_receipt 显示 child_started=false，失败为 exact pre-materialized source/plan namespace；aggregate CPU 0.148653s，output_bytes_before_parent_records=0。两份实际业务原件仅 parent_receipt1581B 和 ARTIFACT_MANIFEST268B。

正常 search 的完整22文件名单确认：九个源码和RUN、十个正常binary_write生成的.hepta-lock旁侧文件，以及两份失败原件。源码与RUN完整回读均与冻结身份一致。不得从这种目录准入失败推断训练品质。

后继TASK为/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-typed-v2-train-pyav11-v2。原九个源码110765B逐字保留；RUN只改task_root，其他字段与预算相同。用独立纯数据stager job1a28d2eda55-774e-7b0b正常succeeded/0：10个文件新建，8个外部原件完整比对，264471B；没有执行模型或候选，也没有覆写文件。stager本身只将十个固定TASK路径由v1换成v2，128MiB/60s/CPU100/nice15不属于科学费用。

后继训练job1a28d2f4e89-774e-7b10，digest287ce8573afc8d2c50272dc8f615d21282f1e0d6f9749bc6ecf540076038415c，正常launched；本次状态快照running。训练原限额600s/1GiB/CPU100/nice15，科学输出96MiB，固定4arms/16proposals/827123params；最新终态与全部输出另验，不在本快照填写成功或收益。旧v1业务目录及旧unknown纯数据stager历史不删除；旧unknown已正常future-fenced，历史结果仍unknown。
