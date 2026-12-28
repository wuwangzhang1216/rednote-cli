<p align="center">
  <img src="docs/assets/banner.png" alt="Rednote CLI — 小红书视频发布、笔记搜索与数据分析" width="100%">
</p>

<p align="center">
  <a href="https://github.com/wuwangzhang1216/rednote-cli/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/wuwangzhang1216/rednote-cli/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-25262c?logo=python&amp;logoColor=white">
  <img alt="macOS + Chrome" src="https://img.shields.io/badge/macOS-Chrome-25262c?logo=apple&amp;logoColor=white">
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-e42b4e"></a>
</p>

<p align="center">
  <b>简体中文</b> · <a href="README.en.md">English</a> · <a href="docs/skill.md">安装 Skill</a> · <a href="docs/commands.md">命令手册</a> · <a href="docs/agents.md">Agent 接入</a> · <a href="https://github.com/wuwangzhang1216/rednote-cli/releases">Releases</a>
</p>

# Rednote CLI

把视频、封面和文案放进同一个文件夹。用终端预览素材，在本机 Chrome 里核对发布页，提交后查回执。创作者和视频制作 Agent 都可以使用同一套命令。

```bash
xhs publish --bundle ./video     # 离线预览，不上传
xhs search "科幻动画" --likes    # 在本次加载的笔记里按点赞量排序
xhs analytics --csv report.csv   # 比较最近两次快照，导出变化
```

> [!IMPORTANT]
> 独立社区项目，与小红书官方无隶属关系。在线操作依赖中文网页界面。请只操作获授权的账号，遵守平台规则。只有显式传入 `--submit` 才会点击发布。

## 给视频制作 Agent 安装 Skill

```bash
npx skills add wuwangzhang1216/rednote-cli --skill rednote-publish
```

安装后可以直接告诉 Agent：

> 用 $rednote-publish 核对成片、封面和文案，准备到指定小红书账号，仅自己可见，停在提交前。

[安装与授权说明](docs/skill.md) · [查看 SKILL.md](skills/rednote-publish/SKILL.md) · [Skill 下载](https://github.com/wuwangzhang1216/rednote-cli/releases/tag/skill-v1.0.0)

Skill 通过 uv 加载固定版本的 CLI。首次使用需要联网。可按授权完成发布并查询回执，提交前必须有匹配的准备记录。

## 先跑一次离线预览

在装有 Google Chrome 的 Mac 上，准备 Python 3.11+、[uv](https://docs.astral.sh/uv/) 和 FFmpeg。以下示例只用临时测试画面，不需要账号。

```bash
brew install uv ffmpeg
git clone https://github.com/wuwangzhang1216/rednote-cli.git
cd rednote-cli
uv sync --python 3.13
uv run xhs doctor
uv run sh examples/preview.sh
```

要在任意目录调用命令，执行 `uv tool install .`。也可以直接在仓库内使用 `uv run xhs`。如果已有同名的 `xhs` 命令，请使用等价入口 `uv run rednote`，避免覆盖原工具。

## 从成片到回执

### 1 · 组织素材

```text
video/
├── night.mp4
├── night_cover.jpg
└── caption.md
```

`caption.md` 的第一行是标题，空行后写正文。也支持 `night_封面.jpg` 和 `文案.md`。

```markdown
# 夜里拍雨，快门怎么选

同一盏路灯下，慢快门把雨拉成线，快快门留下一颗颗水珠。

#摄影技巧 #视频制作
```

```bash
xhs publish --bundle ./video
xhs login       # 在独立 Chrome 窗口登录并保持窗口打开
xhs status
```

### 2 · 在浏览器检查成稿

以下命令**会上传文件**，停在编辑页。将昵称换成创作中心实际显示的名字。示例使用「仅自己可见」，如作品含 AI 合成内容，请在准备和提交两步都加上 `--ai`。

```bash
creator="你的创作者昵称"
xhs publish --bundle ./video --creator "$creator" --visibility private --prepare
```

准备阶段会核对自定义封面、话题关联和可见性。定位可用 `--city 上海 --location 外滩` 指定，需要唯一精确匹配。平台可能自动保存草稿。

### 3 · 确认标题后提交

> [!WARNING]
> 这一步会真实提交。先核对编辑页，再以相同参数运行。首次直接使用 `--submit` 也可能完成上传和提交。请勿把它当作预览命令。

```bash
xhs publish --bundle ./video --creator "$creator" --visibility private \
  --submit --confirm-title "夜里拍雨，快门怎么选"

xhs receipt --creator "$creator" --title "夜里拍雨，快门怎么选"
```

平台接受提交后，笔记可能仍在审核。若结果不明，先检查笔记管理和本地回执。CLI 在点击前写入提交记录，同一档案、昵称和视频的重复尝试将被拦截。

## 搜索与复盘

| 目标 | 命令 | 范围 |
|---|---|---|
| 找到相关选题 | `xhs search "夜景摄影" --likes --limit 5 --open` | 当前加载的搜索结果，保留页面 |
| 记录一次表现 | `xhs snapshot --pages 2` | 当前账号创作看板，最多两页 |
| 间隔采样 | `xhs watch --minutes 60 --count 2` | 前台采两次后自动退出 |
| 查自己的笔记 | `xhs notes 夜景` | 最新本地快照 |
| 对比观看、收藏、涨粉等 | `xhs analytics 夜景` | 最近两次快照，按标题和发布时间匹配 |
| 计算 CPC 和 CPA | `xhs ad-report examples/ads.csv` | 本地样本表，不创建广告 |

## 交给另一个 Agent

`publish`、`receipt`、`search` 等命令返回 JSON，`watch` 每轮输出一行 JSON。下面是准备阶段的部分示例字段。

```json
{
  "title": "夜里拍雨，快门怎么选",
  "visibility": "仅自己可见",
  "topics": ["摄影技巧", "视频制作"],
  "uploaded": true,
  "cover_applied": true,
  "submitted": false
}
```

[Agent 接入指南](docs/agents.md) 包含参数约定、确认边界、退出码和异常恢复。[完整命令手册](docs/commands.md) 说明多账号、项目目录和数据存储。

## 已验证的范围

- **本地** · 单元测试使用临时数据。可选 Chrome 测试在隔离页面检查选片、填写和回读。
- **线上** · 打包前在 macOS 上用专用短片跑通过一次私密提交，核对了自定义封面、两个话题、地点、AI 声明和管理页可见性。公开发布和多页线上采集尚未验证。
- **隐私** · 默认数据目录为 `~/Library/Application Support/RednoteCLI`。浏览器档案、回执和截图可能含敏感信息，请勿提交到 Git。详见 [安全说明](SECURITY.md)。

## 开发与许可

欢迎提交可复现的问题或改进。请先阅读 [贡献指南](CONTRIBUTING.md)。本项目使用 [MIT 许可](LICENSE)。部分浏览器适配代码改编自 [xhs-publisher-enhanced](https://github.com/huixuedai-arch/xhs-publisher-enhanced/tree/e4751c3013d4c7184ebc8fae0ff3f4e778e77500)，保留[原始许可](src/rednote_cli/vendor/LICENSE)。
