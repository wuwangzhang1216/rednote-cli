"""Opt-in check of the editor adapter in an isolated local Chrome tab."""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from rednote_cli import main as app


def check():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        proc, call = app.launch(root / "profile", headless=True)
        try:
            c, _ = app.tab(call)
            html = """<body>发布笔记 笔记管理<div class="creator-tab">上传视频</div>
            <input type="file" class="upload-input" accept="video/*"><div class="d-input"><input placeholder="标题"></div>
            <div class="tiptap ProseMirror" contenteditable="true"></div>
            <div class="preview-new"><span class="name">demo.mp4</span>重新上传</div>
            <video></video><button onclick="window.clicked=true">发布</button></body>"""
            c._evaluate(
                "document.write("
                + json.dumps(html)
                + ");document.close();Object.defineProperty(document.querySelector('video'),'duration',{value:3})"
            )
            video = root / "demo.mp4"
            video.touch()
            info = dict(title="测试", content="首段\n\n第二段", video=str(video), seconds=3)
            with patch.object(app, "CREATOR", "null"):
                app.fill(c, info)
            assert (
                c._evaluate("document.querySelector('.upload-input').files[0].name")
                == "demo.mp4"
            )
            assert not c._evaluate("window.clicked")
            c.disconnect()
        finally:
            proc.terminate()
            proc.wait(timeout=15)
    print("Local editor check passed.")


if __name__ == "__main__":
    check()
