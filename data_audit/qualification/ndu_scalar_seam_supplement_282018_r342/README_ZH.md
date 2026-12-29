# C1 控制接缝：原失败与独立补充验证

## 结果与原因

原七参数 envelope 资格完成 102 项，其中 101 项通过。唯一失败是最优 carry 接缝上的 service_cost 中央差分，误差为 5.1744362866701366e-6。原结果保持 all_passed=false；[原始输入](../../../experiments/multimodal_output_portfolio/scalar_seam_supplement_v1/inputs/ORIGINAL_RESULT.json) 按原字节保存。

接缝两侧 value 一阶连续、二阶导数不同。若中心位于理想接缝，中央差分满足
\[
D(h)=V'(d)+\tfrac14\{V''_+-V''_-\}h+O(h^2).
\]
本例两侧曲率为 1.5099830032184174 与 0.1535324108763937，跳跃为 1.3564505923420236。它预测原步长的领先偏差为 5.174448365562529e-6，与原实际误差相差 -1.2078892392387527e-11。

补充版本在执行前固定使用 \(2D(h/2)-D(h)\)，保持原 absolute/relative 容差 2e-7、2e-6；原 h=2^-16，新 h/2=2^-17。理想 C1 接缝下它消去一阶偏差；二阶余项需要两侧三阶导数界，值求解误差另以 5 epsilon/h 进入。实际 F64 中心与理想接缝的微小偏移也单列，普通点值观察没有被称作严格舍入界。完整推导见 [METHOD_ZH.md](../../../experiments/multimodal_output_portfolio/scalar_seam_supplement_v1/METHOD_ZH.md)。

## 固定菜单的实际观察

5 个原有跨接缝方向全部执行；新增 10 次重新优化，原中央差分和原失败完整保留。

| 方向 | 补充差分减去解析梯度 |
| --- | ---: |
| budget | 1.266139970645952e-12 |
| deadline_probability | 2.132627408002463e-12 |
| dt | -7.507217070212846e-12 |
| discount | -5.291267424212265e-12 |
| service_cost | 7.861489237370733e-13 |

每个方向的新两侧活动集与原活动集一致。全部 **37/37 检查通过**；440 次隐式根均完成，最大观察 residual 为 1.1102230246251565e-16。此次 beta=lambda=0 的固定接缝剖面使 H 为线性，因此实际隐式迭代数为 0；不能把 440 次调用写成 440 次非线性收敛。

执行记录为 ROG job 1a2c19a34c9-49c7-15384，H exit 0、完整 durable 双流 EOF。科学阶段 0.021190281 秒仅是本次运行计时。Torch 导入、模型 forward/backward、优化器更新及 RNG 均为 0。

[RESULT.original.json](RESULT.original.json) 是 106365 B 原件；[RUN_SUMMARY.json](RUN_SUMMARY.json) 是从原件抽取的摘要。完整源、冻结输入和 launcher 已发布在 [scalar_seam_supplement_v1](../../../experiments/multimodal_output_portfolio/scalar_seam_supplement_v1/)。

## 完整证据

[Hepta_NDU_Seam_Supplement_Evidence_R342.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-c824047c36448191993cf83b1b197595_8da960a3c0b48191a74898256d846263&account_id=personal) 共 118620 B、19 成员，SHA-256 为 fbb085e629084dda0d6e29c010b1d7b2698db6766c42c9a04514591fd3805fc8。

全文件版本、SHA-256、前后身份和 ZIP 成员字节/CRC均已核验。证据回收没有再次执行科学入口。原失败、补充成功与自然任务的实际质量分别报告；本记录不改变原 101/102 的历史。
