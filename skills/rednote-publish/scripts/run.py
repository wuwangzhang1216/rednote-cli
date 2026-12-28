# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "rednote-cli @ https://github.com/wuwangzhang1216/rednote-cli/releases/download/v0.1.0/rednote_cli-0.1.0-py3-none-any.whl#sha256=5c869e89d18fc92e43c39b6b7d5d33682509841d5155cb566cbd27a3f3cea3ea",
# ]
# ///
"""Small, isolated adapter to Rednote CLI's publishing workflow."""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from rednote_cli import main as cli
from rednote_cli import publication


def configure():
    """Use a machine-local profile mapping, never settings from a video bundle."""
    path = Path.home() / ".config/rednote-publish/profile.json"
    config = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if "XHS_HOME" not in os.environ and config.get("home"):
        cli.HOME = Path(config["home"]).expanduser()
    if "XHS_LIBRARY" not in os.environ and config.get("library"):
        cli.LIB = Path(config["library"]).expanduser()
    return config.get("account", "default")


def parse(argv, account):
    parser = argparse.ArgumentParser(prog="rednote-publish", allow_abbrev=False)
    parser.add_argument("--account", default=account)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in (
        "doctor",
        "login",
        "status",
        "refresh",
        "receipt",
        "preview",
        "prepare",
        "submit",
    ):
        p = commands.add_parser(action, allow_abbrev=False)
        if action in ("receipt", "prepare", "submit"):
            p.add_argument("--creator", required=True)
        if action == "receipt":
            p.add_argument("--title", required=True)
        if action in ("preview", "prepare", "submit"):
            source = p.add_mutually_exclusive_group(required=True)
            source.add_argument("--bundle", type=Path)
            source.add_argument("--project")
            p.add_argument("--version", default="")
        if action in ("prepare", "submit"):
            p.add_argument("--visibility", required=True, choices=("private", "public"))
            p.add_argument("--ai", action="store_true")
            p.add_argument("--topic", action="append")
            p.add_argument("--city")
            p.add_argument("--location")
        if action == "submit":
            p.add_argument("--confirm-title", required=True)
            p.add_argument("--video-sha256", required=True, help="video_sha256 from prepare")
    args = parser.parse_args(argv)
    if not re.fullmatch("[a-z0-9_-]{1,32}", args.account):
        parser.error("无效的账号档案名")
    return args


def check_prepared(a):
    """CLI v0.1.0 permits direct submission. Require the exact local prepare record here."""
    a.submit = True
    info = cli.bundle(a.bundle, a.version) if a.bundle else cli.pack(a.project, a.version)
    plan = publication.plan(a, info)
    video = publication.digest(plan["video"])
    if video != a.video_sha256:
        raise ValueError("视频与准备结果不同，请重新核对素材")
    base = cli.HOME / a.account / "submissions" / publication.sign(a.creator + video)
    if (base / "attempt.json").exists():
        raise ValueError("已尝试提交，请查 receipt，勿重复提交")
    # Mirror the state key of the pinned wheel. A mismatch must stop before opening Chrome.
    key = publication.sign(
        json.dumps(
            [
                plan,
                publication.digest(plan["cover"]),
                a.creator,
                a.visibility,
                a.ai,
                a.location,
                a.city,
            ],
            sort_keys=True,
        )
    )
    state = base / (key + ".json")
    if not state.is_file():
        raise ValueError("未找到完全匹配的 prepare 记录，禁止直接提交")
    saved = json.loads(state.read_text(encoding="utf-8"))
    expected = dict(
        video_sha256=video,
        creator=a.creator,
        title=plan["title"],
        visibility=publication.PERMS[a.visibility],
        ai=a.ai,
        topics=plan["tags"],
        submitted=False,
        uploaded=True,
        cover_applied=True,
    )
    if not saved.get("tab") or any(saved.get(k) != v for k, v in expected.items()):
        raise ValueError("准备记录与本次请求不符，已停止")


def build_args(a):
    out = ["--account", a.account]
    if a.action in ("doctor", "login", "status", "refresh"):
        return out + [a.action]
    if a.action == "receipt":
        return out + ["receipt", "--creator=" + a.creator, "--title=" + a.title]
    out += ["publish"]
    if a.bundle:
        out += ["--bundle=" + str(a.bundle.absolute())]
    else:
        out += ["--project=" + a.project]
    if a.version:
        out += ["--version=" + a.version]
    if a.action == "preview":
        return out
    out += ["--creator=" + a.creator, "--visibility=" + a.visibility]
    if a.ai:
        out.append("--ai")
    for tag in a.topic or []:
        out.append("--topic=" + tag)
    if a.city or a.location:
        if not (a.city and a.location):
            raise ValueError("城市和地点需同时指定")
        out += ["--city=" + a.city, "--location=" + a.location]
    if a.action == "prepare":
        return out + ["--prepare"]
    if a.action != "submit":
        raise ValueError("未知动作")
    check_prepared(a)
    return out + ["--submit", "--confirm-title=" + a.confirm_title]


if __name__ == "__main__":
    try:
        sys.argv = ["rednote", *build_args(parse(sys.argv[1:], configure()))]
    except (ValueError, OSError) as error:
        sys.exit(str(error))
    cli.cli()
