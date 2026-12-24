# hard MAC preparation v2：实际有限资格通过

原科学资格 H1a2a596738e-d253-17197 实际 exit0；父端与 child exit0、最终 ECHILD、完整输出/持久化/终态确认/双EOF。固定 source publication 为 51a910c11756cf1b14591741f038e12f1576f3ac，freeze 为 2d74a37214c663d7651c21df42f670fd17e24ebc1d3d6ba8bfcd32bf85897c8c。

53 项有限用例全部符合预期，其中32项应拒绝。父端完整核对5120个合成锚点和2个精确合成LP证明，未重解LP、未重算成本，未读取原科学输入或调用模型。完整同一运行的父端耗时6.588559018秒，父CPU0.255099172秒；这是资格与收尾成本，不是模型推理性能。

ALL_ORIGINAL_OUTPUTS.tar.xz 保存该运行全部16件原文件，原始总1558243字节；包含完整 RESULT/DRIVER_RESULT、5份压缩逐行记录、父结果和各原manifest。压缩包31908字节，SHA256 a4451cd2ba8f86c15f59e8c72e0fe17ddae6236e6e257223ad9b4db1a218b621。原结果首末身份在独立打包 H1a2a5992e0b-d253-171c7 内全核，并完整逐成员读取归档验证；该任务实际exit0。

CASE_RESULTS.jsonl 是原gzip的完整无损解码；originals/ 内三件均为原字节。首次v1资格失败仍在 runtime_revision_v2/qualification_v1_failed/，没有覆盖或改写。

这项通过使成本提取和方向求解可以进入各自的实际阶段；它没有证明真实模型存在满足硬成本约束的改进方向。
