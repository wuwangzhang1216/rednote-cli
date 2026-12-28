# 命令手册

`xhs` 和 `rednote` 等价。全局参数放在子命令前，例如 `xhs --account studio status`。运行 `xhs --help`、`xhs publish --help` 查看全部选项。全局 `--version` 打印软件版本，`publish --version` 指定文件名片段。

## 环境与账号

| 命令 | 行为 |
|---|---|
| `doctor` | 报告 Chrome、ffprobe、素材库和本地状态。请检查 JSON 字段，返回 0 只代表诊断已运行 |
| `login` | 打开独立浏览器，用户完成登录。命令成功只代表窗口已打开 |
| `status` | 检查当前窗口的创作中心菜单 |
| `refresh` | 必要时重开专用浏览器并复核登录。未识别时保留页面，不保证延长会话 |
| `manage` | 打开笔记管理，编辑和删除由用户在页面中操作 |
| `ads` | 打开聚光官网，不创建计划或扣费 |

每个档案固定使用同一个账号。默认别名 default，可用小写英文、数字、下划线及连字符，最长 32 字符。昵称和档案别名是独立字段。遇到扫码或验证时让账号持有人处理。

| 环境变量 | 默认值 |
|---|---|
| XHS_LIBRARY | 当前目录。设为含 01_项目名 等目录的父目录 |
| XHS_CHROME | /Applications/Google Chrome.app/Contents/MacOS/Google Chrome |
| XHS_HOME | ~/Library/Application Support/RednoteCLI，使用私有本地目录 |

## 素材与提交

- `xhs projects` 枚举编号目录下的 MP4。仅当前层级，过滤文件名含“试听”的视频。
- `xhs publish --project 01 --version 竖版` 选择唯一匹配版本。也可以使用 `--bundle ./video`。目录中必须有视频、唯一同名后缀 _cover.jpg 或 _封面.jpg 的封面、一个 caption.md 或文件名含“文案”的文本文件。支持 .md 和 .txt。
- 默认离线预览。下列三个选项互斥。

| 选项 | 上传视频 | 自动封面与话题关联 | 点击发布 |
|---|---|---|---|
| 无 | 否 | 否 | 否 |
| --fill | 是 | 否 | 否 |
| --prepare | 是 | 是 | 否 |
| --submit | 首次上传或复用准备页 | 是 | 是 |

准备和提交要求 `--creator` 精确匹配昵称并明确传入 `--visibility private` 或 `--visibility public`。仅实测私密模式。标题最多 20 字符，正文和话题合计限 1000 字符，网页还可能实施其他限制。可重复指定 `--topic` 覆盖从正文提取的话题。空白分隔的井号词将移到末尾并在站内逐一匹配，最多 10 个。避免在正文中混用其他以井号开头的词。按内容选择 `--ai`。可选定位需要同时指定城市和地点。

`xhs receipt --creator "页面昵称" --title "完整标题"` 核对管理页当前已加载的唯一同名笔记。没有匹配、标题重复或没有审核标记都不能证明审核状态。回执记录包括提交尝试时间、编辑截图和页面结果，存放在 XHS_HOME 下的对应档案中。

## 搜索和分析

- `search 关键词 --open --likes --limit 5` 保留新标签并按显示点赞量排列已加载卡片，数量上限 1–100。搜索词会发给平台。
- `snapshot --pages 2` 请求至多两页创作看板数据。默认 1 页，可指定 1–50 页。以网页可见时间范围为准。
- `watch --minutes 60 --count 3 --pages 1` 立即采样，之后按分钟等待。采满退出，Ctrl+C 中止。没有后台任务。
- `notes [关键词]` 在最新快照内按标题子串或本地标识筛选。
- `analytics [关键词] --csv ./report.csv` 输出最近两次快照的差值。CSV 必须是新文件。第一份快照没有增量。用标题和发布时间生成本地标识，改名会影响对比。请保持采集页数一致。
- `ad-report examples/ads.csv` 按计划名汇总消费、展现、点击与转化，计算点击率、CPC 和 CPA。使用 UTF-8 表头，消费单位为元。请去掉合计行，避免重叠周期。分母为零时结果为 null。
