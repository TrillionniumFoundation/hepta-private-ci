# 固定三候选的外部实际比较

用户日期：2026-12-22，America/New_York。

## 实际结论

三组预先固定的候选均完成技术执行与父端独立保存值复核；三组均未满足外部质量/像素非退化约束。均匀及固定epsilon的MAC约束均通过。原cheap门先行规则使三组CE保持not_evaluated/null；本结果不推出根NDU升降。

| 固定候选 | 平均quality差 | 平均pixel error差 | 平均reward差 | 平均q+ selected-path MAC差 | quality下降行/512 | pixel上升行/512 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 7103/k4 | -1.683700066e-8 | 1.473861080e-7 | -1.683271142e-8 | -8.578469230e-7 | 423 | 413 |
| 8207/k6 | -7.164684312e-9 | 8.655623184e-8 | -7.162869801e-9 | -3.629021636e-7 | 439 | 488 |
| 9301/k4 | -2.314632726e-8 | 2.816847692e-7 | -2.314557159e-8 | -1.511339920e-7 | 426 | 479 |

表中小数为精确有理数的近似显示，完整分子/分母及全部负行在三份SUMMARY.json。Root独立核对15个均值差恒等式和9个同权重support公式；每个support精确为(511/512)*(sum/512)+(1/512)*max。不是对368MB全部原始数组重新运行第二个科学程序。

## 实际运行与费用

H 1a2aba86cc6-d253-235a1；请求摘要6514f14ddf02507cff219aa8b8a7d09d3711d4858a64346ffae48d18ab523079。原H退出0、完整/持久/终态、双EOF4769/0；child退出0，owner最终ECHILD，首错/IO错/cleanup为空。

总计3102次实际forward，1179894次Dense返回/验证，1986174720注册Linear MAC（generator1879990848、actor106183872），433254个q+节点；0新reverse、0新方向或外部参数选择。历史9216次reverse继续单列，历史reverse MAC未知。每点512当前baseline，三点1536 fresh行，0历史cache/hit；不是把旧域baseline移来比较。

collector入口至最终RESULT/MANIFEST及hash库存墙钟260.637046294秒，collector进程CPU25.321383872秒；后者不是完整子进程树CPU。H3000秒为上限，不是本次实际时长或连续研究时长。

## 原件和接收范围

原运行产生145件368278004 B，完整manifest保留每件身份，仍位于ROG的 /home/qian-qi/.cache/ndu-usps-train-external-evaluation-runtime-282018167c22-v1/science_run_v1。

本次Git提交包含Root完整接收的outer RESULT802027 B、MANIFEST18282 B、八件parent/费用文件及三份完整SUMMARY，另有H/terminal与Root精确复核。368MB整体及所有TRACE/NPZ尚未全部传入Git，不把清单当作完整二进制归档。父端实际程序已完整检查48卷/1776选中NPY、保存law/数组及3点角色恢复；相应实际报告在本目录。

## 研究含义与下一诊断

原训练域九门接受结果保持。本次外部失效表明“训练512上的epsilon权重鲁棒性”不能替代对新context分布的控制。当前证据尚不能把原因归于某一个encoder表示、参数一阶方向、二阶余项或浮点误差；后继必须用本次同一k4/k6/k4及同一96字对齐，不能借旧k2/k3/k2像素分解充当本次归因。

原协议硬门失败与全局NDU降低是不同命题。可另行冻结保存payload的CE诊断，保留本次CE=null；不得用后续诊断改写原选择规则、择优报告或把已看过的外部样本重新叫作未见测试。
