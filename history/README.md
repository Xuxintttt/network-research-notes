# 第十问的开发记录与复验

[阅读《第十问》](../notes/10.md) · [五页 PDF](../papers/10.pdf) · [全部版本与行号](versions.json) · [六段连续差异](changes.diff)

## 当场先打开哪两处

先打开 [3.0.0 的第 68 至 70 行](run/3.0.0.txt#L68-L70)，再打开 [3.0.1 的第 63 至 76 行](run/3.0.1.txt#L63-L76)。前者每 0.2 秒等一次，最多等 25 次。后者取出最近的故障阶段，再决定等待多久。最后看[当年的 retry_delay](context.txt#L1-L8)，能读到四个等待档位和无法分类时的保守默认值。

以下链接里的行号相对于节选。原文件中的起止行可在 versions.json 中按版本查到。七份 run() 是只供审阅的源文本，依赖原模块的其他函数和系统服务，不能当成独立程序运行。

1. [3.0.0 基线](run/3.0.0.txt)保留守护、转发和停止检查。退出转发进程之后再等下一轮。
2. [3.0.1](run/3.0.1.txt)加入按故障类别调整的等待。与基线的[差异](changes.diff#L1-L26)。
3. [3.7.1](run/3.7.1.txt)处理配置变化、取址请求和中断。对读[配置识别函数](context.txt#L10-L25)与[差异](changes.diff#L27-L86)。
4. [4.5.0](run/4.5.0.txt)加入启动隔离、中断采样与异常进程清理顺序。对读[隔离函数](context.txt#L27-L34)与[差异](changes.diff#L87-L156)。
5. [4.6.0](run/4.6.0.txt)加入链路、取址、首次放行与恢复的分类记录。[差异](changes.diff#L157-L236)。
6. [4.7.3](run/4.7.3.txt)加入同一配置下的自动取址判断。对读[本地证据筛选](https://github.com/Xuxintttt/MiniGate-Solo/blob/6c7e1bd42c0252df2f53fa3f65202c2633bb2818/mac/solo.py#L317-L338)与[差异](changes.diff#L237-L312)。
7. [4.7.4](run/4.7.4.txt)把拨号原因与界面提示分开，选定事件触发受限采样。对读[事件附近的采样](https://github.com/Xuxintttt/MiniGate-Solo/blob/3fe7bc1ea6ae50217a8342c297b821d56f67bbd0/mac/solo.py#L470-L489)与[差异](changes.diff#L313-L341)。

## 源码的来历与证据限制

按版本号整理了 19 份可比快照。17 份来自同名版本的 Source.zip，均与各自留存的摘要清单核对。3.9.2 和 4.7.2 来自本地源码目录。按 UTF-8 读取、统一为 LF 换行，用 [Python AST](https://docs.python.org/3/library/ast.html#ast.AST.end_lineno) 找出顶层 run()，从 def 起到最后一个语句的末行，保留内部注释，末尾留一个换行符。每份节选记录 SHA-256。相同函数体只存一份，body 字段指向这份记录中最早出现该文本的快照。

本次还把完整 mac/solo.py 与 [4.7.0](https://github.com/Xuxintttt/MiniGate-Solo/blob/fd0fc5d4a0ac2c738dbb141534bc3c330cd20beb/mac/solo.py)、[4.7.2 Desktop](https://github.com/Xuxintttt/MiniGate-Solo-Desktop/blob/5d1b0c26bac30c76441317ea66616b0725b0bf95/mac/solo.py)、[4.7.3](https://github.com/Xuxintttt/MiniGate-Solo/blob/6c7e1bd42c0252df2f53fa3f65202c2633bb2818/mac/solo.py) 和 [4.7.4](https://github.com/Xuxintttt/MiniGate-Solo/blob/3fe7bc1ea6ae50217a8342c297b821d56f67bbd0/mac/solo.py) 的公开源码分别核对。统一换行后，这四份分别与对应的本地文件相同。即使 run() 不变，周边函数和依赖仍可能发生变化。

摘要用于检查手上的副本有无变化，不能独立证明文件的创作时间。早期压缩包和私人会话没有整体公开。六次是比较这些快照能看到的变化，不能排除中间有更多编辑、回退或未保存的实验。这里未重写 MiniGate Solo 的任何提交。

## 哪些判断来自当时的记录

- 12 月 24 日，作者反馈网络恢复不稳、页面局部加载困难。3.0.1 的延时策略是同阶段改动之一，无法据此判定页面故障的唯一原因。
- 12 月 25 日，作者要求换 Wi-Fi 后保留受邀的管理能力。取址重试曾反复收回入口，随后限制为每个请求一次。没有以第二个真实热点的长期测试来支撑普遍可靠性。
- 12 月 26 至 27 日，作者要求补强断线恢复、浏览器检查和故障分辨。恢复顺序与日志记录分属两个版本。
- 12 月 28 日，作者要求原有保护下自动重取地址，随后明确追问取址成功后的 SSH 与 DNS 失败。原维护记录中有两次 7 秒和两次 9 秒的模拟对照。下文是为《第十问》新做的复验，计数分开。
- 本次在 4.7.4 上另外复跑 [自动触发条件](https://github.com/Xuxintttt/MiniGate-Solo/blob/3fe7bc1ea6ae50217a8342c297b821d56f67bbd0/tests/test_auto_lease.py)、[换网过程](https://github.com/Xuxintttt/MiniGate-Solo/blob/3fe7bc1ea6ae50217a8342c297b821d56f67bbd0/tests/test_wifi_transition.py) 和 [恢复主循环](https://github.com/Xuxintttt/MiniGate-Solo/blob/3fe7bc1ea6ae50217a8342c297b821d56f67bbd0/tests/test_lease_recovery.py) 三组测试，分别通过 13、8、7 个用例。使用虚构时钟和替身组件，没有启动真实网关，也没有给全部旧版本补做设备实测。

## 第二问的关键对照

[4.7.1 的两处旧时限](context.txt#L36-L42)分别为外层 5 秒和内层 7 秒。[4.7.2 原回归用例](https://github.com/Xuxintttt/MiniGate-Solo-Desktop/blob/5d1b0c26bac30c76441317ea66616b0725b0bf95/gateway/dns_control_budget_test.go#L95-L159)把第二次答复延迟设为 1.05 秒。按 4.2 秒的首次等待和 0.12 秒的间隔计算，5.37 秒足以触发对旧外层限制的质疑，却没有测试内层 7 秒的边界。

本次固定第二次答复需要 3 秒，第一轮耗尽时限。每组各跑三次。

- 原版 4.7.3 的第二次调用三次均只剩 2,679 ms，结果均为 SERVFAIL。
- 临时对照把内层等待预算改成 9 秒，外层参数仍是 8 秒。三次都在 7,321 ms 得到 NOERROR。对照用 Go overlay，仅在测试进程中生效。
- 正式 4.7.4 的同一输入三次都在 7,321 ms 得到 NOERROR。[指定问题判断](https://github.com/Xuxintttt/MiniGate-Solo/blob/3fe7bc1ea6ae50217a8342c297b821d56f67bbd0/gateway/dns_check.go#L17-L28)与[有效检查窗口](https://github.com/Xuxintttt/MiniGate-Solo/blob/3fe7bc1ea6ae50217a8342c297b821d56f67bbd0/gateway/dns.go#L438-L453)共同限制 9 秒预算。单次上限仍是 4.2 秒。普通查询继续用 7 秒。

两次尝试的超时使用嵌套上下文。子上下文不能把父上下文的较早截止向后推，见 [Go context](https://pkg.go.dev/context#WithDeadline)。总预算扩大到 9 秒只改变此次对照的等待余量。上游主动返回失败、证书异常、许可丢失和两次都等不到答复仍然失败。数据保存在 [dns-results.json](experiments/dns-results.json)。

这里模拟了 HTTPS 传输和 dig 回执，实际调用网关的 dnsReply 和 checkControls。没有运行系统 dig、访问公网或测量真实 DNS 服务器。单次数字会随调度变化。这个实验验证一个能导致失败的机制，不能据此断定所有现场 DNS 或 SSH 异常都来自它。

## 复查方法

在本文集根目录运行以下命令，第一条只需 Python 标准库。可选第二条还可以对手上的单个源码文件或版本源码压缩包核对行号、函数摘要与已记录的压缩包摘要。

```sh
python history/check.py
python history/check.py 4.7.4 MiniGateSolo-4.7.4-Source.zip
```

完整重做 DNS 对照需要 [4.7.3 源码包](https://github.com/Xuxintttt/MiniGate-Solo/releases/download/v4.7.3/MiniGateSolo-4.7.3-Source.zip)、[4.7.4 源码包](https://github.com/Xuxintttt/MiniGate-Solo/releases/download/v4.7.4/MiniGateSolo-4.7.4-Source.zip)和本地 Go 1.27.x。请取上述项目自行发布的 Source.zip。GitHub 自动生成的源码归档具有不同的封装与摘要。

```sh
python history/experiments/replay_dns.py MiniGateSolo-4.7.3-Source.zip MiniGateSolo-4.7.4-Source.zip > my-replay.json
```

[复验脚本](experiments/replay_dns.py)先验证两个压缩包摘要，只在临时目录解出 gateway。旧版使用当时保留的[诊断测试](experiments/incident_diagnostic_test.go)，新版用[公开测试矩阵](https://github.com/Xuxintttt/MiniGate-Solo/blob/3fe7bc1ea6ae50217a8342c297b821d56f67bbd0/gateway/control_matrix_test.go)。Go 使用包内依赖，禁用外部依赖下载。旧版和新版各七个矩阵条件，临时对照只跑长等待条件，均重复三次，共 45 条矩阵记录。原短等待对照和普通查询预算检查单列。在 Windows x64、Go 1.27.5 上完成。

生成单篇 PDF 使用 [原排版依赖](../REPRODUCE.md)和 `python scripts/ten_pdf.py`。前九问的四篇分稿和 30 页合订本保持第一版内容。
