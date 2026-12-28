"""Offline regression tests. All generated media and reports live in a temporary directory."""

import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import Mock, patch

from rednote_cli import main, publication
from rednote_cli.dashboard import read_table
from rednote_cli.discover import search


class Tests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.folder = self.root / "01_项目 一"
        self.folder.mkdir()
        (self.folder / "clip.mp4").touch()
        (self.folder / "clip_cover.jpg").touch()
        (self.folder / "caption.md").write_text(
            "# 标题\n\n正文\n\n#剪辑 #剪辑\n## 备选\n不应上传", encoding="utf-8"
        )
        self.options = Namespace(
            creator="Demo",
            visibility="private",
            ai=True,
            location=None,
            city=None,
            submit=True,
            confirm_title="标题",
            topic=None,
        )
        self.info = dict(
            video=str(self.folder / "clip.mp4"),
            cover=str(self.folder / "clip_cover.jpg"),
            content="正文 #剪辑 #剪辑",
            tags=["剪辑", "剪辑"],
            title="标题",
        )

    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "rednote_cli", *args],
            text=True,
            capture_output=True,
            env=dict(os.environ, XHS_HOME=str(self.root / "state"), XHS_LIBRARY=str(self.root)),
        )

    def test_projects(self):
        self.assertEqual(json.loads(self.invoke("projects").stdout), {"01_项目 一": ["clip"]})

    def test_preview(self):
        with patch.object(
            main.subprocess,
            "check_output",
            return_value=b'{"streams":[{"codec_type":"video"}],"format":{"duration":"2.5"}}',
        ):
            data = main.bundle(self.folder, "")
        self.assertEqual(data["seconds"], 2.5)
        self.assertNotIn("备选", data["content"])
        self.assertEqual(data["title"], "标题")

    def test_ambiguous(self):
        (self.folder / "v2.mp4").touch()
        with self.assertRaisesRegex(ValueError, "--version"):
            main.bundle(self.folder, "")

    def test_cover_conflict(self):
        (self.folder / "clip_封面.jpg").touch()
        with self.assertRaises(ValueError):
            main.bundle(self.folder, "")

    def test_bad_account(self):
        self.assertNotEqual(self.invoke("--account", "../demo", "doctor").returncode, 0)

    def test_explicit_submit(self):
        self.assertEqual(self.invoke("publish", "--project", "01", "--sub").returncode, 2)
        self.assertEqual(
            self.invoke("publish", "--project", "01", "--prepare", "--submit").returncode, 2
        )

    def test_submission_guard(self):
        for field, bad in [
            ("confirm_title", "wrong"),
            ("creator", ""),
            ("visibility", None),
            ("city", "上海"),
        ]:
            args = Namespace(**{**vars(self.options), field: bad})
            with self.subTest(field=field), self.assertRaises(ValueError):
                publication.plan(args, self.info)

    def test_repeat(self):
        d = (
            self.root
            / "submissions"
            / publication.sign("Demo" + publication.digest(self.info["video"]))
        )
        d.mkdir(parents=True)
        (d / "attempt.json").touch()
        with self.assertRaisesRegex(ValueError, "提交尝试"):
            publication.run(self.options, self.info, self.root, *[None] * 6)

    def test_topics(self):
        info = publication.plan(self.options, self.info)
        self.assertEqual(info["tags"], ["剪辑"])
        self.assertEqual(info["content"], "正文")

    def test_search(self):
        c = Mock()
        c._evaluate.return_value = [
            dict(title="A", author="demo", likes="300", path="/explore/" + "a" * 24),
            dict(title="B", author="demo", likes="1.2万", path="/explore/" + "b" * 24),
        ]
        self.assertEqual(search(c, "剪辑", 1, True)["results"][0]["title"], "B")

    def test_page_and_delta(self):
        c = Mock()
        header = "笔记基础信息 曝光 观看 点赞 收藏 评论 分享 涨粉".split()

        def table(title):
            return [
                [
                    header,
                    [title + "\n发布于2026-01-01 08:00", "100", "10", "2", "1", "1", "0", "0"],
                ],
                "共 2 条",
            ]

        c._evaluate.side_effect = [table("A"), True, table("B")]
        rows = read_table(c, 2)
        self.assertEqual(len(rows), 2)
        main.save(self.root, rows)
        rows[0]["观看"] = 19
        main.save(self.root, rows)
        self.assertEqual(main.report(self.root, "A")["notes"][0]["变化"]["观看"], 9)

    def test_csv(self):
        main.save(self.root, [{"标题": "=1+1", "_id": "test"}])
        result = main.report(self.root)
        path = self.root / "report.csv"
        main.export_report(result, path)
        with path.open(encoding="utf-8-sig") as f:
            self.assertEqual(next(csv.DictReader(f))["标题"], "'=1+1")
        with self.assertRaises(FileExistsError):
            main.export_report(result, path)

    def test_ads(self):
        path = Path(__file__).resolve().parents[1] / "examples/ads.csv"
        row = main.ads(path)[0]
        self.assertEqual((row["CPA"], row["CPC"]), (40, 2))
