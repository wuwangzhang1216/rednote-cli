<p align="center"><img src="docs/assets/banner.png" alt="Rednote CLI — Video publishing and analytics for the terminal" width="100%"></p>

<p align="center"><a href="README.md">简体中文</a> · <b>English</b> · <a href="docs/agents.md">Agent integration</a> · <a href="docs/commands.md">Command reference</a></p>

# Rednote CLI

Package a video, cover and caption in one folder. Inspect it offline, prepare a Xiaohongshu post in a dedicated Chrome window, then check its submission receipt. Use the same commands from your terminal or a video production agent.

This unofficial project uses the Chinese Creator Center interface. Online commands require an authorized account and may break when the website changes. The CLI prompts and some JSON keys are in Chinese.

## Install the publishing skill

```bash
npx skills add wuwangzhang1216/rednote-cli --skill rednote-publish
```

Choose the video agent you use. Ask it to “Use $rednote-publish to preview my video bundle without uploading.” The [skill](skills/rednote-publish/SKILL.md) runs a pinned CLI wheel through uv and requires a matching preparation record before submission. It needs local access to the video and Chrome. [Installation guide](docs/skill.md) · [Download](https://github.com/wuwangzhang1216/rednote-cli/releases/tag/skill-v1.0.0)

## Try it offline

On macOS, install Google Chrome and use Python 3.11 or later. The demo generates a three-second test clip locally and deletes it on exit. It never opens Chrome.

```bash
brew install uv ffmpeg
git clone https://github.com/wuwangzhang1216/rednote-cli.git
cd rednote-cli
uv sync --python 3.13
uv run rednote doctor
uv run sh examples/preview.sh
```

Install both `rednote` and `xhs` with `uv tool install .`, or keep using `uv run rednote` from the checkout if you already use a different `xhs` command.

## Prepare a video

Put `night.mp4`, `night_cover.jpg` and `caption.md` in `./video`. Start the caption with a Markdown H1 title, a blank line, then the body. Put space-separated hashtags at the end.

```bash
rednote publish --bundle ./video
rednote login
rednote status
rednote publish --bundle ./video --creator "Exact display name" --visibility private --prepare
```

The first command is offline. Log in inside the dedicated window and leave it open. **Prepare uploads files** and may create a draft. Review the cover, linked topics and visibility. Add `--ai` for AI-generated content. Use both `--city` and `--location` for an exact place match.

**Only after approval**, repeat the same options with `--submit --confirm-title "Exact title"` in place of `--prepare`. Direct submission can upload and submit in one invocation. Never retry an uncertain result. Check `rednote receipt --creator "Exact display name" --title "Exact title"` and the dashboard.

A private submission was verified before packaging. Public visibility and live pagination remain unverified. Submission and approval are separate events.

## Research and measure

```bash
rednote search "摄影技巧" --likes --limit 5
rednote watch --minutes 60 --count 2
rednote notes
rednote analytics --csv report.csv
rednote ad-report examples/ads.csv
```

Search ranks only loaded cards. Watch runs in the foreground and emits one JSON line per sample. Reports compare the two latest local snapshots, matching by title and publication time. Renaming a post breaks that match. Advertising reports use local CSV files only.

Browser profiles, screenshots and receipts stay under `~/Library/Application Support/RednoteCLI`. Keep that directory private. See [security](SECURITY.md), [contributing](CONTRIBUTING.md) and the [MIT license](LICENSE). Browser adapter portions derive from [xhs-publisher-enhanced](https://github.com/huixuedai-arch/xhs-publisher-enhanced/tree/e4751c3013d4c7184ebc8fae0ff3f4e778e77500) under its [original license](src/rednote_cli/vendor/LICENSE).
