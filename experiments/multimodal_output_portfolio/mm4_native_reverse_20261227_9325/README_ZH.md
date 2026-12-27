# 实际 MM4 全图 NDU 反向：固定连续终端的四方向资格

唯一科学执行已完成，原生 worker 正常退出。17 个实际四模态物理图、136 次 LINEARIZE、8 次 VJP，以及四组方向各两步长的 8 个有限差分检验全部通过。保存证据随后经独立只读程序完整校验。

## 资格覆盖

输入是既有 development P18_08/P31_06 的两行真实冻结 embedding，形状为 2×4×768。中心点使用原 23 块、829,287 参数的真实 base checkpoint，以及明确声明的非零 probe actuator/critic。新增 actuator 16,140 参数、critic 115 参数；probe 不等于保存的 B2 shared 训练模型。

每个点重新构建全部物理图，中心点执行 8 次 native LINEARIZE 和 8 次 VJP；16 个扰动点各执行 8 次 fresh LINEARIZE。全部上下文在同一实际 native session 中新建，没有从 JSON 恢复 handle。两行费用规则先同时准入，保留原 terminal/current/root/critic 的费用位置。

固定新终端为：

G = 3/5 + (1/32) × sum_m mean(tanh(output_m[selected missing coordinates]))。

它只使用观测 mask 所确定的坐标，理想值域为 (0.475, 0.725)，在所有 FD 点保持同一定义。它是接线探针，未读取硬 target，也未执行 codec 或硬输出生成。目标身份为 0d60628f3a2cb6998f8c3a8f1e6ac988c77a4e3e4563a5178d66603fd160b040。

| 方向 | 从保存的实际 bars 重算的导数 | 两步长最大绝对误差 |
|---|---:|---:|
| generator：四模态残差 weight/bias | 0.0053021149846529305 | 1.3017278227556162e-12 |
| physical：body 与 modal drive | -0.00007766038489061546 | 2.6849076889719214e-13 |
| critic：weight/bias | -0.0021795681232634483 | 1.2785745118898406e-11 |
| embedding：两行固定切向方向 | 0.0000009450578977994274 | 1.3419777410305945e-13 |

FD 步长固定为 2^-12、2^-13。中心目标值为 0.5336810997294978。科学 STATUS 墙钟时间 689.1650695039425 秒；累计 user CPU 457.642751 秒、system CPU 9.626077 秒、峰值 RSS 297,608 KiB。该 STATUS 在最后归档前生成；authoritative job 最终 exit 0、stderr 0、output complete/durable。

## 完整留存与独立读回

原始 typed retention 的去重 raw 字节为 3,954,117,636，压缩 evidence 字节为 904,492,354。完整原始 ZIP 为 937,107,177 字节，SHA256：

3988697144eecfe04e159adf1ddf9bd277267ff77d19a2060cd555e66d7b97d7

远端 rog 保留路径：

/home/qian-qi/work/ndu-mm4-live-vector-93254713-20261227-v1/actual_v1.original.zip

独立 reader 检验了 71,725 个 ZIP members 的长度、SHA 和 CRC、54,437 个 CAS blobs、17,265 条逻辑记录的字节身份，并完整验证选定的 612 张 typed graphs。146 个 native requests/returns 的序号、命令、wire digest 和正常结束状态均配对。它从保存的参数/embedding bars 重算四个方向导数，并从 17 个 typed scalar 返回与 ledger、point 文件、row/terminal identity 的绑定重算 8 个 FD。

独立 reader 的首次执行在 NumPy/OpenBLAS 导入时因未固定线程而失败，尚未处理 archive。失败原件保留；同一 reader、同一 archive、同一 1 GiB 上限，显式固定 BLAS/OMP 线程为 1 后独立新执行通过，13.688520127907395 秒。科学实验未重跑。

本 Git 材料包包含冻结源码、原始 RESULT/STATUS/PROTOCOL、小型执行记录及独立读回证据。完整 937 MB 原始 archive 仅按上述远端路径与 SHA 保留，不能将该路径或读回成功说成完整 archive 已上传 GitHub。

## 可得结论与剩余距离

此前“只有标量 C0/CE 反向、MM4 没有真实向量 VJP 运行”的工程缺口已被这次限定资格关闭。它支持实际生成器、物理状态、策略概率和 embedding 输入之间的完整反传接线，在声明的四组方向与此固定连续终端上数值一致。

这不构成全部 845,542 参数坐标的 FD 证明，也没有证明原硬质量可微。foundation encoder 本体未执行、其权重 VJP 未接；优化器步数为 0，未获得语义质量提升、动态菜单胜过静态最强基线、未见数据泛化或全局最优性的证据。下一研究将使用另行绑定的监督连续终端，必须独立冻结目标、label alignment、源码与一次更新协议。
