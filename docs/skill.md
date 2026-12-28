# 安装 Rednote Publish

[Skill 源码](../skills/rednote-publish/SKILL.md) · [CLI 接入](agents.md) · [完整命令](commands.md)

## 让视频制作 Agent 安装

将下面这段发给目标 Agent。

> 请安装 https://github.com/wuwangzhang1216/rednote-cli/tree/main/skills/rednote-publish 中的 rednote-publish Skill。安装后只运行 doctor 和本地 preview，检查依赖和交付目录。不要上传或发布。

使用支持 Agent Skills 的客户端时，也可在终端运行下列命令，选择目标 Agent 和安装范围。

```bash
npx skills add wuwangzhang1216/rednote-cli --skill rednote-publish
```

如果使用 Codex 的内置安装器，也可在对话中输入：

```text
$skill-installer install https://github.com/wuwangzhang1216/rednote-cli/tree/main/skills/rednote-publish
```

选择一种方式即可。安装后在新对话中输入 `$rednote-publish`。若客户端没有刷新技能列表，重启客户端。也可下载 [独立安装包](https://github.com/wuwangzhang1216/rednote-cli/releases/tag/skill-v1.0.0)，把整个 rednote-publish 文件夹放入客户端的技能目录。

## 运行条件

- macOS、Chrome、uv、ffprobe。用 Homebrew 时可运行 `brew install uv ffmpeg`。首次运行需要联网，uv 会按需准备 Python 3.11+，并使用固定版本和 SHA-256 的 Rednote CLI 0.1.0 wheel。无需全局安装同名命令。
- 需要目标 Agent 能在装有 Chrome 的同一台机器上运行命令并读取成片。远程环境不会继承本地登录。首次使用在专用窗口扫码。
- 默认使用独立的 default 档案。若已有本工具的专用档案，可在技能目录之外的 `~/.config/rednote-publish/profile.json` 指定已有路径。以下字段均可省略。home 指向包含各档案的上级目录，不要指向日常 Chrome 用户目录。环境变量 XHS_HOME、XHS_LIBRARY 和参数 --account 优先。不要存储 Cookie 或密码。

```json
{
  "home": "~/Library/Application Support/RednoteCLI",
  "account": "studio",
  "library": "~/Movies/Exports"
}
```

## 交给制作 Agent 的提示词

**只做预览**

> 用 $rednote-publish 检查刚导出的成片目录。告诉我选中的视频、时长、封面、标题、正文和话题，不上传。

**准备后停下**

> 用 $rednote-publish 把这条含 AI 配音的成片准备到「示例账号」，仅自己可见。应用独立封面，按正文关联话题，勾选 AI 声明。给我看编辑页核对结果，先不要提交。

**完整私密发布**

> 用 $rednote-publish 将指定目录里的成片发布到「示例账号」，仅自己可见，添加 AI 合成声明。核对素材和可见性后提交一次，返回笔记管理中的标题、可见性、审核结果和平台时间。不要重复发帖。

替换为实际昵称和作品信息。只有明确要求公开时才用 public。准备会上传真实素材，平台可能保留草稿。退出 3、网络中断或回执不明时，查询后台，不重复提交。

## 验证安装

从仓库根目录或安装后的技能目录定位 `scripts/run.py`。下面的两条命令均不触发上传。

```bash
RUN="skills/rednote-publish/scripts/run.py"
uv run --no-config --script "$RUN" doctor
uv run --no-config --script "$RUN" preview --bundle "/path/to/video"
```

交付示例为 demo.mp4、demo_cover.jpg 和 caption.md。中文命名也支持 demo_封面.jpg 和 文案.md。在同一套输入和设置下，submit 必须匹配 prepare 返回的标题、视频摘要及本地记录。不要在不同机器间传输浏览器资料、准备记录或截图。操作限制与验证范围见 [README](../README.md)。
