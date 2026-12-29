# Stage 468：实际四模态 A/R 闭合，B路径阻断已定位，native源码已安装

A/R/B源码来源为50ec1553d53cd2250db6d2b6e07a259aa9dcd371。本提交保留成功与失败，不把计划写成实验结果。

## 四模态实际执行

A成功1102命名调用、2368逻辑返回、4587帧、48 bundle/192硬输出，未读目标或训练。独立R完整读取A的34+99归档成员及192输出，比较405624节点、3402数组、89210192数组字节。root又完整核R自身27成员SHA/CRC/EOF。没有重建owner或重生成A；恢复后的已有seal/hash完整性会重新计算。

A/R闭合后转运2 descriptor和8目标，共155221B，全部源/目的逐字相同。实际IO为11次源读、11次目的写尝试、11次目的读尝试：含一回读超时、一多余源读、一被create-only拒绝的重复写。第一份成功write_0_3回执的本地原字被覆盖，保全缺口公开保留，源和当前目的完整读回仍相同。私有工具正文和安装packet不发布Git。

B的24控制文件实际安装通过后启动。B失败于descriptor的private/targets相对路径与已验收targets目的路径不一致。失败前2 descriptor已返回，首payload打开失败，0完整payload/0decode；targets7与baseline_score1命名尝试，全部reserved/returned科学work为0，无training阶段。完整失败normal、child两流、prefix和生产器保全receipt见training_B_failed_v2r1；独立两归档验收另行执行。显式恢复版正在实现，复用原A、绑定新consumer与旧来源，旧失败工作计入预算，不静默重跑。

## 理论及原生实现

radial_noise_basis_v1给出连续径向Hamiltonian精确正交换基不变，但有限2m轴向stencil一般不变性为假。两个反例、18 Fraction/Q(sqrt2)检查、C4一步O(h^2)界及条件全局O(h)证明完整保留；max/Stop光滑性、费用、IEEE及边界误差没有省略。componentwise是不同连续偏好。

多噪声native15源经过全文peer，实际source安装1a2b6f2dead-d253-3ca6a成功657/0B，全28成员核对。资格执行器另经peer和source安装1a2b6ffd4cf-d253-3cc2f成功628/0B、13文件/5AST/22成员/156检查。实际compile、test和数值资格尚未执行；未来固定92forward/21VJP区分测试88/17和真实管道4/4。输入CFL精确二进制判断16m nu^2 h<=27；普通F64根和导数范围独立。

## 仓库与HIA

固定main dae7到1dc642a的241变化逐项覆盖，54Python/42实质Markdown全文、127JSON/1032保存元数据检查；15图形二进制仅身份与来源。负质量、较慢性能、病态条件数和原坐标瞬态放大保留。

同版完整HIA发现表明direct x86-64当前50primitive没有F64/tensor/tanh入口。instruction catalog和manifest catalog是不同身份域，不能因hash不同判断部署漂移。实际FREE T4创建及bind已由资源线取得，完整环境交接另存；ready不是encoder资格，既有ROG合同不迁移。

前瞻七视频来自P17/P37两个participant，不能当七个独立participant。桥V1独审发现export_checkpoint_once未判preserve失败返回的HOLD，原版保留并明确修订。下一步继续B恢复和真实训练、native编译资格、前瞻窗口/encoder及独立评分。没有声明所有blocker、全局神经权重最优、foundation收益或20小时持续研究完成，没有定时续研任务。

## 本次B完整失败摘要

```json
{
  "actual_named_attempts": {
    "baseline_score": 1,
    "targets": 7
  },
  "all_recorded_scientific_work_reserved_and_returned_zero": true,
  "automatic_retry": false,
  "child_bytes": {
    "stderr": 4994,
    "stdout": 176
  },
  "complete_payload_reads": 0,
  "completed_study_results": 0,
  "control_archive": {
    "bytes": 1620550,
    "sha256": "4c87449fe92251e03423bdadb8dab2031c86b1fb7107cd876b38d2b5ed5337e2"
  },
  "control_archive_members": 101,
  "descriptor_complete_reads": 2,
  "failure_evidence_verified": true,
  "independent_archive_readback": "pending separate readonly review",
  "job_id": "1a2b70297f3-d253-3ccb1",
  "max_rss_kib": 472820,
  "normal_bytes": {
    "stderr": 311,
    "stdout": 174
  },
  "normal_complete_durable": true,
  "normal_exit": 1,
  "outer_wall_seconds": 82.4531178700272,
  "payload_open_attempts": 1,
  "primary_error": {
    "message": "[Errno 2] No such file or directory: '/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r1/private_after_A_R/02/private/targets/0.raw'",
    "type": "FileNotFoundError"
  },
  "prior_A_admitted": true,
  "producer_archive_preservation_passed": true,
  "repair": "new consumer binds admitted destination pins and immutable legacy A/R provenance; preserve failed B and include prior work",
  "restored_without_replay": true,
  "schema": "ndu.modal4.root-B-initial-failure-review.v1",
  "science_archive": {
    "bytes": 3147814,
    "sha256": "4ce07d126664b5149413879b27f3a0af828e574ab8aa8fe7272f00f3fc7a6ef3"
  },
  "science_archive_members": 46,
  "scientific_success": false,
  "stage": "baseline_score",
  "target_decodes": 0,
  "training_phase_created": false,
  "work_wall_seconds": 79.78874542890117
}
```
