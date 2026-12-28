"""Exercise the standalone skill with the real CLI, substituting only the browser and media probe."""

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from rednote_cli import main, publication

script = Path(__file__).resolve().parents[1] / "skills/rednote-publish/scripts/run.py"
spec = importlib.util.spec_from_file_location("skill_runner", script)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class SkillTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / "night clip"
        self.folder.mkdir()
        (self.folder / "demo.mp4").write_bytes(b"demo")
        (self.folder / "demo_cover.jpg").write_bytes(b"cover")
        (self.folder / "caption.md").write_text("# 雨夜\n\n街头拍摄。 #摄影", encoding="utf-8")
        self.options = [
            "--bundle",
            str(self.folder),
            "--creator",
            "Demo",
            "--visibility",
            "private",
            "--ai",
            "--city",
            "上海",
            "--location",
            "外滩",
        ]
        self.enterContext(patch.object(main, "HOME", self.root / "home"))
        self.enterContext(
            patch.object(
                main.subprocess,
                "check_output",
                return_value=b'{"streams":[{"codec_type":"video"}],"format":{"duration":"3"}}',
            )
        )
        self.browser = Mock()
        self.browser._send.return_value = {"data": ""}
        self.editor = self.enterContext(patch.object(publication, "Editor")).return_value
        self.editor.cover.return_value = "cover-preview"
        self.editor.location.return_value = "外滩"
        self.editor.button.return_value = (100, 100)
        self.editor.j.side_effect = lambda expr: (
            "发布成功"
            if expr == "document.body.innerText"
            else ("cover-preview" if "backgroundImage" in expr else False)
        )
        call = Mock(
            return_value=[
                dict(
                    id="test",
                    url="https://creator.xiaohongshu.com/publish/demo",
                    webSocketDebuggerUrl="ws://127.0.0.1:1234/test",
                )
            ]
        )
        call.return_value = Mock(json=Mock(return_value=call.return_value))
        self.enterContext(patch.object(main, "endpoint", return_value=call))
        self.tab = self.enterContext(
            patch.object(main, "tab", return_value=(self.browser, "test"))
        )
        self.enterContext(patch.object(main, "signed", return_value=True))
        self.enterContext(patch.object(main, "fill"))
        self.enterContext(patch.object(main, "connect"))
        self.enterContext(
            patch.object(main.backend, "XiaohongshuPublisher", return_value=self.browser)
        )
        self.enterContext(
            patch.object(publication, "lookup", return_value={"review": "审核中"})
        )
        self.enterContext(patch.object(publication.time, "sleep"))

    def invoke(self, *args):
        out = io.StringIO()
        cmd = runner.build_args(runner.parse(args, "studio"))
        with patch.object(sys, "argv", ["rednote", *cmd]), redirect_stdout(out):
            main.main()
        return json.loads(out.getvalue())

    def submit(self, opts, record):
        return self.invoke(
            "submit", *opts, "--confirm-title", "雨夜", "--video-sha256", record["video_sha256"]
        )

    def test_flow(self):
        self.assertEqual(self.invoke("preview", *self.options[:2])["title"], "雨夜")
        self.tab.assert_not_called()
        prepared = self.invoke("prepare", *self.options)
        self.assertFalse(prepared["submitted"])
        self.editor.mouse.assert_not_called()
        result = self.submit(self.options, prepared)
        self.assertTrue(result["submitted"])
        self.assertEqual(result["manager"]["review"], "审核中")
        self.assertEqual(
            self.invoke("receipt", "--creator", "Demo", "--title", "雨夜"), result["manager"]
        )
        with self.assertRaisesRegex(ValueError, "已尝试"):
            self.submit(self.options, prepared)
        self.editor.mouse.assert_called_once()
        self.tab.assert_called_once()

    def test_unprepared(self):
        digest = publication.digest(self.folder / "demo.mp4")
        with self.assertRaisesRegex(ValueError, "prepare"):
            self.submit(self.options, {"video_sha256": digest})
        self.tab.assert_not_called()

    def test_changes_block_submission(self):
        prepared = self.invoke("prepare", *self.options)
        for arg in ("public", "different"):
            changed = self.options.copy()
            changed[5 if arg == "public" else 3] = arg
            with self.assertRaises(ValueError):
                self.submit(changed, prepared)
        for file in ["demo_cover.jpg", "caption.md", "demo.mp4"]:
            path = self.folder / file
            before = path.read_bytes()
            path.write_bytes(before + b"!")
            with self.assertRaises(ValueError):
                self.submit(self.options, prepared)
            path.write_bytes(before)
        self.editor.mouse.assert_not_called()

    def test_uncertain_click(self):
        prepared = self.invoke("prepare", *self.options)
        self.editor.j.side_effect = lambda expr: (
            "cover-preview" if "backgroundImage" in expr else ""
        )
        with self.assertRaises(SystemExit) as err:
            self.submit(self.options, prepared)
        self.assertEqual(err.exception.code, 3)
        with self.assertRaisesRegex(ValueError, "已尝试"):
            self.submit(self.options, prepared)
        self.editor.mouse.assert_called_once()
