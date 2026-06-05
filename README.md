# openKylin 启动性能分析与优化工具

`okboot` 是一个面向 openKylin 客户端启动性能赛题的 Python CLI 工具。它在目标系统本机采集启动数据，使用多 Agent 协作方式完成阶段拆解、关键路径分析、瓶颈识别、优化建议生成、交互式应用、回滚和报告输出。

DeepSeek API 是可选增强能力。默认情况下工具完全依赖规则引擎运行；后续只需要补充 `okboot/agents/llm.py` 中的 `DeepSeekClient.complete()` 即可接入模型。启用后，`report --llm deepseek` 只会把结构化指标、瓶颈和优化建议传给模型，不允许模型直接执行命令。

## 快速开始

```bash
python -m okboot collect
python -m okboot analyze
python -m okboot propose
python -m okboot report
python -m okboot report --llm deepseek
python -m okboot validate
```

应用优化需要 root 权限，并且会逐项确认：

```bash
sudo python -m okboot apply
sudo python -m okboot rollback --run-id <run_id>
```

## 计时边界

本工具默认不统计 BIOS/UEFI、自检、固件和 Grub 菜单等待时间。采集和报告以 `systemd-analyze` 与 `journalctl -o short-monotonic` 为基础，关注：

- 内核完成后到图形登录界面就绪。
- 用户登录后到桌面可用。

“图形登录界面就绪”会结合 `display-manager`、`graphical.target`、journal 事件推断；“桌面可用”会结合 session、桌面 shell、任务栏/启动器、常用应用和基础能力探测估算。报告会明确说明推断依据。

## 多 Agent 分工

- `CollectorAgent`：采集 systemd、journal、服务、会话和进程数据。
- `TimelineAgent`：拆解启动阶段并生成结构化指标。
- `BottleneckAgent`：识别关键链和慢服务。
- `OptimizerAgent`：基于规则库生成优化建议。
- `ValidatorAgent`：验证登录、网络、声音、输入法和常用应用能力。
- `ReporterAgent`：输出 Markdown 与 JSON 报告。
- `LLMAgent`：可选调用 DeepSeek 生成解释性分析文本。

## 安全边界

工具不会默认关闭 `display-manager`、`dbus`、`NetworkManager` 等基础服务。所有优化动作都必须交互确认，并记录回滚信息。建议在 openKylin 虚拟机或可恢复测试机上完成多轮基线采集和优化验证。
