# B2 V3 取消运行：只读留存

原科学作业 1a2a696bd16-d253-18a5b 的 h 权威终态为 cancelled=true、exit_code=-15、timed_out=false。stdout/stderr 均0B不等于没有执行。原件现已封存，未重新导入候选、加载ELF、调用Reader/native、训练或评价E。

## 实际阶段

|原记录|实际情况|
|---|---|
|bootstrap进程开始／完整A2 RESULT|4／3|
|完整Reader CALL_RESULT／CALL_BEGIN|236／237|
|未配对开始|第四个bootstrap的CALL_044_BEGIN.json|
|完整bootstrap envelope|3|
|闭合generation／完整unit|0／0|
|native返回记录／已观察phase native预留|0／0|
|learner E_RELEASE／E调用记录|不存在／0|

前三个bootstrap各64个窗口；第四个有44份完整窗口结果和一个开始后无结果的窗口。以冻结源每次Reader前先记录BEGIN、每BEGIN一次调用且无自动重试为条件，Reader入口数界为[236,237]。最后一次不被追认为进入或完成，原第四个A2无最终RESULT，phase也无PROCESS_RESULT/OUTER_OBSERVATION/完整成本投影。

冻结driver先完成八次bootstrap才构造StudyChain。当前没有CHAIN_EVENTS、SCIENTIFIC_RESULT、CONTROLLER_TERMINAL、E_RELEASE、E_RELEASE_EVENT、GROSS_AND_SHARED_COST、COST_RECORDS。不能报告56单元/112代完成，也不作效用比较。next-use T2与ledger V1∪V2错配由root另行记录；本次尚未实际触达该分支，不能把预先发现的代码错误写成已发生的数值失败。

## 成本边界

前三个完整bootstrap gross合计64.977555632s，cgroup CPU为60.626339s；内部phase计时是嵌套分项，不能再相加。原prospective首probe到第四phase开始前的同域CLOCK_MONOTONIC前缀为66.443805861s，原cgroup CPU增量61.500730s，已留cgroup peak422297600B。

这些都是已保存测量的前缀。第四个实际进程和最后在途窗口发生在该前缀之后，不能记零。完整科学active、全cgroup CPU和物理写入量仍为null/UNKNOWN。h started到取消的Unix墙钟差81.523s是外层生命周期记录，不能充当缺失的科学gross或CPU总量。历史raw-to-result未知没有变零。

0 native的结论限定为实际保留记录及仅进入validation_parent bootstrap的冻结执行阶段；不是由空stdio推断。收档只将study内现有输入/输出和curator catalog按不透明字节复制，没有打开官方dataset源或语义读取E标签/指标；curator准备身份元数据不等于learner解封E。

## 字节与身份

complete-v1/CANCELLED_STUDY_RAW_V1.tar.gz为20282170B，SHA256：
063c1a4ba93b78549f555150158576c5ab18fd084e09c710eeb61792b65bf194。

1890成员，展开89087556B，包含study全部1733常规文件、原h runtime13控制文件、formal目录43文件、冻结88源及清单、收档原件。study资产binary按字节保留而未执行。formal中取消后加入的评审按真实目录归档，不反称启动输入。

每个member重开逐块等于原字节，所有原件SHA/stat和目录frontier前后相同。88源与原c9f9a920…清单一致；这不代替被取消进程未完成的自身final source guard。归档不是文件系统崩溃原子快照，不重建inode或空目录。

只读collector1a2a69d9972-d253-18b36权威exit0仅证明封存成功，原科学-15保持。43个至多480000B连续literal pieces见complete-v1/GIT_PARTS_MANIFEST_V1.json；SHA与Git blob OID均固定，root唯一发布refs。

## 收档自身

未执行collector V1有两处正则转义问题，执行前在另存V2改为明确[0-9]，V1原稿保留；实际只执行一次修正collector，0科学重跑。只读SSH拒绝与工具64KiB上限拒绝保存在COLLECTION_EXECUTION_RECEIPTS_V1.json，不归为科学失败。67372B观察JSON已按同文件version分块原字节读回。后续新版本运行需独立授权。
