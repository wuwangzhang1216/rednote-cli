import argparse
import contextlib
import csv
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

import requests
from websockets.sync.client import connect

from . import publication
from .dashboard import read_table
from .discover import search
from .vendor import cdp_publish as backend

LIB = Path(os.environ.get("XHS_LIBRARY", Path.cwd())).expanduser()
HOME = Path(
    os.environ.get("XHS_HOME", Path.home() / "Library/Application Support/RednoteCLI")
).expanduser()
CHROME = os.environ.get(
    "XHS_CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
)
CREATOR = "https://creator.xiaohongshu.com"
METRICS = ["曝光", "观看", "点赞", "评论", "收藏", "分享", "涨粉"]


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def stamp():
    return datetime.now(UTC).isoformat(timespec="microseconds")


def show(x):
    print(json.dumps(x, ensure_ascii=False, indent=2), flush=True)


def files(d):
    return sorted(p for p in d.glob("*.mp4") if "试听" not in p.name and not p.is_symlink())


def pack(project, version):
    check(project.isdigit(), "请指定项目编号")
    dirs = list(LIB.glob(project.zfill(2) + "_*"))
    check(len(dirs) == 1 and not dirs[0].is_symlink(), "找不到唯一项目")
    return bundle(dirs[0], version)


def bundle(d, version):
    check(d.is_dir() and not d.is_symlink(), "请选择交付目录")
    d = d.resolve()
    clips = [p for p in files(d) if version in p.stem]
    check(
        len(clips) == 1,
        "用 --version 指定一个版本，可选 " + str([p.stem for p in files(d)]),
    )
    v = clips[0]
    covers = [d / (v.stem + suffix) for suffix in ("_封面.jpg", "_cover.jpg")]
    matches = [p for p in covers if p.is_file() and not p.is_symlink()]
    check(len(matches) == 1, "请提供唯一的同名 _封面.jpg 或 _cover.jpg")
    c = matches[0]
    docs = [
        p
        for p in d.iterdir()
        if ("文案" in p.stem or p.stem == "caption")
        if p.is_file() and not p.is_symlink() and p.suffix.lower() in (".md", ".txt")
    ]
    check(len(docs) == 1, "请提供唯一的文案.md 或 caption.md")
    raw = docs[0].read_text(encoding="utf-8-sig").strip()
    check(raw, "文案不能为空")
    head = raw.splitlines()[0]
    sections = re.split(r"(?m)^## +(.+?) *$", raw)
    parts = dict(zip(sections[1::2], sections[2::2]))
    title = parts.get("标题", head.removeprefix("# ")).strip()
    body = (
        parts.get("正文", parts.get("中文发布正文", "\n".join(sections[0].splitlines()[1:])))
        .split("\n---")[0]
        .strip()
    )
    check(title and "\n" not in title and body and "## " not in body, "请核实文案格式")
    meta = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=codec_type",
                "-of",
                "json",
                v,
            ]
        )
    )
    check(any(i["codec_type"] == "video" for i in meta["streams"]), "无画面")
    return dict(
        video=str(v),
        seconds=round(float(meta["format"]["duration"]), 2),
        cover=str(c),
        title=title,
        content=body,
        tags=re.findall(r"(?<!\S)#([^#\s]+)", body),
        review="核对账号、版本、封面、话题、定位、合成声明和可见性。",
    )


def endpoint(profile):
    port, path = (profile / "DevToolsActivePort").read_text().splitlines()[:2]
    url = "http://127.0.0.1:" + str(int(port))
    s = requests.Session()
    s.trust_env = False

    def call(route, method="GET"):
        r = s.request(method, url + "/json/" + route, timeout=3, allow_redirects=False)
        r.raise_for_status()
        return r

    check(
        call("version").json()["webSocketDebuggerUrl"].endswith(path),
        "浏览器会话不匹配",
    )
    return call


def launch(profile, headless=False):
    profile.mkdir(parents=True, exist_ok=True)
    flags = (
        [
            "--headless=new",
            "--disable-background-networking",
            "--host-resolver-rules=MAP * ~NOTFOUND",
        ]
        if headless
        else []
    )
    proc = subprocess.Popen(
        [
            CHROME,
            "--user-data-dir=" + str(profile),
            "--remote-debugging-port=0",
            "--remote-debugging-address=127.0.0.1",
            "--no-first-run",
            "--no-default-browser-check",
            *flags,
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    for i in range(80):
        time.sleep(0.15)
        try:
            return proc, endpoint(profile)
        except (OSError, ValueError, KeyError):
            pass
    raise ValueError("专用 Chrome 未启动，请检查安装或已打开的专用窗口")


def tab(call, url="about:blank"):
    t = call("new?" + quote(url, safe=":/"), "PUT").json()
    w = t["webSocketDebuggerUrl"]
    check(w.startswith("ws://127.0.0.1:"), "仅支持本机专用浏览器")
    client = backend.XiaohongshuPublisher()
    client.ws = connect(w, proxy=None, open_timeout=5)
    return client, t["id"]


def signed(client):
    for i in range(25):
        if client._evaluate("location.origin") != CREATOR:
            return False
        if client._evaluate(
            'document.body.innerText.includes("笔记管理") && document.body.innerText.includes("发布笔记")'
        ):
            return True
        time.sleep(0.25)
    return False


def fill(client, info):
    client._click_video_tab()
    check(signed(client), "上传前未能确认创作服务平台")
    client._upload_video(info["video"])
    # Transcoding completes independently of whether a publish control is visible.
    deadline = time.monotonic() + max(180, Path(info["video"]).stat().st_size / 65536 + 90)
    while True:
        state = client._evaluate("""(()=>{const el=document.querySelector('.preview-new .name');
          const text=document.body.innerText.split('设置封面')[0];
          return [el?.innerText.trim(),text.includes('重新上传'),/上传中|取消上传|转码中|处理中/.test(text),/上传失败|转码失败|上传出错/.test(text),document.querySelector('video')?.duration||0]})()""")
        check(not state[3], "平台报告上传或转码失败，请核对编辑页")
        if (
            state[0] == Path(info["video"]).name
            and state[1]
            and not state[2]
            and abs(state[4] - info["seconds"]) < 1
        ):
            break
        check(time.monotonic() < deadline, "无法确认上传完成，请核对编辑页，勿自动重传")
        time.sleep(1)
    return write_copy(client, info)


def write_copy(client, info):
    check(signed(client), "转码后页面已变化")
    client._fill_title(info["title"])
    client._fill_content(info["content"])
    time.sleep(1)
    actual = client._evaluate(
        """[document.querySelector('div.d-input input,input[placeholder*="标题"],input.d-text')?.value,document.querySelector('div.tiptap.ProseMirror,div.ProseMirror[contenteditable=true],div.ql-editor')?.innerText]"""
    )

    def clean(s):
        return "".join((s or "").split())

    check(
        actual and [clean(x) for x in actual] == [clean(info[k]) for k in ("title", "content")],
        "编辑器回读不一致，请检查当前页面，勿重复上传",
    )


def save(store, rows):
    check(
        rows and all(r.get("_id") for r in rows) and len({r["_id"] for r in rows}) == len(rows),
        "数据为空、缺少 ID 或有重复，未写快照",
    )
    store.mkdir(parents=True, exist_ok=True)
    now = stamp()
    target = store / (now.replace(":", "-") + ".json")
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(time=now, rows=rows), ensure_ascii=False))
    tmp.rename(target)
    return target


def report(store, term=""):
    snaps = sorted(store.glob("*.json"))
    check(snaps, "还没有快照，先运行 snapshot")
    cur = json.loads(snaps[-1].read_text())
    prev = json.loads(snaps[-2].read_text()) if len(snaps) > 1 else {}
    old = {x["_id"]: x for x in prev.get("rows", [])}
    result = []
    for row in cur["rows"]:
        if term not in row["_id"] and term not in row["标题"]:
            continue
        before = old.get(row["_id"], {})
        delta = {
            k: row[k] - before[k]
            for k in METRICS
            if all(isinstance(x.get(k), (float, int)) for x in [row, before])
        }
        result.append({**row, "变化": delta or None})
    return dict(time=cur["time"], previous=prev.get("time"), notes=result)


def export_report(r, dest):
    fields = ["_id", "标题", "发布时间", *METRICS, "封面点击率", "人均观看时长"]

    def safe(x):
        return (
            "'" + x if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")) else x
        )

    check(r["notes"], "没有匹配的笔记")
    with open(dest, "x", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["本次 UTC", "上次 UTC", *fields, *["变化_" + k for k in METRICS]])
        for row in r["notes"]:
            delta = row.get("变化") or {}
            w.writerow(
                [
                    r["time"],
                    r["previous"],
                    *[safe(row.get(k)) for k in fields],
                    *[delta.get(k) for k in METRICS],
                ]
            )


def ads(file):
    with open(file, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    check(rows, "投放表为空")
    sums = {}
    for row in rows:
        key = row["计划名称"].strip()
        vals = [
            float(row[k].strip().replace(",", ""))
            for k in ["消费", "展现量", "点击量", "转化量"]
        ]
        check(key and all(math.isfinite(n) and n >= 0 for n in vals), "投放数据不完整")
        sums[key] = [x + y for x, y in zip(sums.get(key, [0] * 4), vals)]
    return [
        dict(
            计划=k,
            消费元=round(c, 2),
            展现=i,
            点击=t,
            转化=v,
            点击率百分比=round(100 * t / i, 2) if i else None,
            CPC=round(c / t, 2) if t else None,
            CPA=round(c / v, 2) if v else None,
        )
        for k, (c, i, t, v) in sums.items()
    ]


def main():
    parser = argparse.ArgumentParser(
        prog="xhs", allow_abbrev=False, description="小红书运营工具 · 默认只预览，广告只读"
    )
    from importlib.metadata import version

    parser.add_argument(
        "--version", action="version", version="rednote-cli " + version("rednote-cli")
    )
    parser.add_argument("--account", default="default", help="独立 Chrome 档案名")
    cmd = parser.add_subparsers(dest="action", required=True)
    for name, desc in [
        ("doctor", "检查依赖"),
        ("projects", "本地成片"),
        ("login", "打开独立浏览器登录"),
        ("search", "站内搜索当前加载的公开笔记"),
        ("refresh", "打开官方页面复核会话，失效时保留登录页"),
        ("status", "检查当前登录界面"),
        ("receipt", "核对后台已加载列表中的唯一同名笔记"),
        ("manage", "打开笔记管理"),
        ("ads", "打开聚光官网"),
        ("snapshot", "采集创作后台笔记指标"),
        ("watch", "定时采集指标，前台运行"),
        ("notes", "从本地快照查笔记"),
        ("analytics", "对比最近两次快照"),
        ("ad-report", "汇总本地投放 CSV"),
        ("publish", "预览、上传、准备或显式提交"),
    ]:
        p = cmd.add_parser(name, help=desc, allow_abbrev=False)
        if name == "search":
            p.add_argument("keyword")
            p.add_argument("--limit", type=int, default=10)
            p.add_argument(
                "--likes", action="store_true", help="仅在加载结果内按显示点赞量排序"
            )
            p.add_argument("--open", action="store_true", help="保留搜索结果页面")
        if name == "receipt":
            p.add_argument("--creator", required=True)
            p.add_argument("--title", required=True)
        if name == "publish":
            src = p.add_mutually_exclusive_group(required=True)
            src.add_argument("--project")
            src.add_argument(
                "--bundle",
                type=Path,
                help="外部成片目录，含视频、同名_封面.jpg、文案.md",
            )
            p.add_argument("--version", default="")
            publication.options(p)
        if name in ["notes", "analytics"]:
            p.add_argument("keyword", nargs="?", default="")
        if name == "ad-report":
            p.add_argument("file")
        if name in ["snapshot", "watch"]:
            p.add_argument("--pages", type=int, default=1)
        if name == "watch":
            p.add_argument("--minutes", type=int, default=60)
            p.add_argument("--count", type=int, default=3)
        if name == "analytics":
            p.add_argument("--csv", help="另存 CSV，不覆盖已有文件")
    a = parser.parse_args()
    op = a.action
    check(
        re.fullmatch("[a-z0-9_-]{1,32}", a.account),
        "账号别名用小写英文、数字、短横线或下划线",
    )
    base = HOME / a.account
    profile = base / "Chrome"
    store = base / "snapshots"
    if op == "publish" and (a.submit or a.prepare):
        check(
            a.creator and a.visibility, "请明确传入 --creator 和 --visibility private 或 public"
        )
    if op == "projects":
        check(LIB.is_dir(), "XHS_LIBRARY 目录不存在")
        return show(
            {
                d.name: [p.stem for p in files(d)]
                for d in sorted(LIB.iterdir())
                if re.match(r"^\d+_", d.name) and d.is_dir() and not d.is_symlink() and files(d)
            }
        )
    if op == "doctor":
        return show(
            dict(
                chrome=Path(CHROME).is_file(),
                ffprobe=shutil.which("ffprobe"),
                library=LIB.is_dir(),
                account=a.account,
                profile=profile.exists(),
                snapshots=len(list(store.glob("*.json"))),
            )
        )
    if op == "ad-report":
        return show(ads(a.file))
    if op in ["notes", "analytics"]:
        r = report(store, a.keyword)
        if op == "analytics" and a.csv:
            export_report(r, a.csv)
        return show(
            r
            if op == "analytics"
            else [{k: x[k] for k in ("_id", "标题", "发布时间", "观看")} for x in r["notes"]]
        )
    if op == "publish":
        info = pack(a.project, a.version) if a.project else bundle(a.bundle, a.version)
        if a.submit or a.prepare:
            publication.plan(a, info)  # Reject bad options before opening Chrome.
        if not (a.fill or a.prepare or a.submit):
            return show(info)
    check(
        1 <= getattr(a, "pages", 1) <= 50
        and getattr(a, "minutes", 60) >= 1
        and getattr(a, "count", 1) > 0,
        "请指定有效页数、分钟和次数",
    )
    try:
        call = endpoint(profile)
    except (OSError, ValueError, KeyError):
        check(op in ["login", "ads", "refresh"], "未连接专用窗口，请先运行 login")
        proc, call = launch(profile)
    if op == "receipt":
        with contextlib.redirect_stdout(io.StringIO()):
            result = publication.lookup(call, tab, a.creator, a.title)
        return show(result)
    if op == "publish" and (a.prepare or a.submit):
        with contextlib.redirect_stdout(io.StringIO()):
            result = publication.run(a, info, base, call, tab, backend, connect, fill, signed)
        show(result)
        if a.submit and result.get("submitted") is not True:
            sys.exit(3)
        return
    if op in ["login", "ads"]:
        url = CREATOR + "/new/home" if op == "login" else "https://ad.xiaohongshu.com/"
        call("new?" + url, "PUT")
        return show(dict(window=a.account, url=url, action="请在专用窗口完成登录或核对账号"))
    if op in ("search", "refresh"):
        if op == "search":
            check(1 <= a.limit <= 100, "数量范围 1 到 100")
        client, tid = tab(call)
        keep = True
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                if op == "search":
                    result = search(client, a.keyword, a.limit, a.likes)
                    keep = a.open
                else:
                    client._navigate(CREATOR + "/new/home")
                    keep = not signed(client)
                    result = dict(
                        profile=a.account,
                        creator_ui=not keep,
                        action="请在保留的官方页面检查登录，完成后运行 xhs status"
                        if keep
                        else "创作中心登录有效，未强制续期",
                    )
            show(result)
            if op == "refresh" and keep:
                sys.exit(2)
        finally:
            client.disconnect()
            if not keep:
                with contextlib.suppress(Exception):
                    call("close/" + tid)
        return
    for i in range(getattr(a, "count", 1)):
        client, tid = tab(call)
        keep = op in ["publish", "manage"]
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                client._navigate(
                    backend.XHS_CREATOR_URL if op == "publish" else CREATOR + "/new/home"
                )
                ok = signed(client)
                if op != "status":
                    check(ok, "未识别登录状态，请先检查专用窗口和验证码")
                if op == "manage":
                    check(
                        client._evaluate(
                            """(()=>{const el=[...document.querySelectorAll('a,span,div')].find(e=>e.innerText?.trim()==='笔记管理'&&e.offsetWidth);if(!el)return false;el.click();return true})()"""
                        ),
                        "未找到笔记管理入口",
                    )
                if op == "publish":
                    fill(client, info)
                if op in ["watch", "snapshot"]:
                    client._navigate(backend.XHS_CONTENT_DATA_URL)
                    check(signed(client), "未进入数据看板")
                    rows = read_table(client, a.pages)
                    saved = save(store, rows)
        finally:
            client.disconnect()
            if not keep:
                with contextlib.suppress(Exception):
                    call("close/" + tid)
        if op == "status":
            show(dict(profile=a.account, creator_ui=ok))
            if not ok:
                sys.exit(2)
        elif op == "manage":
            show("已点击笔记管理，请在页面查看、编辑或管理笔记")
        elif op == "publish":
            show(
                dict(
                    status="已上传并回读标题正文，未点击发布",
                    uploaded=True,
                    published=False,
                    video=info["video"],
                    title=info["title"],
                    cover_applied=False,
                    cover=info["cover"],
                    review=info["review"],
                )
            )
        else:
            print(
                json.dumps(
                    dict(snapshot=str(saved), count=len(rows), pages_requested=a.pages),
                    ensure_ascii=False,
                ),
                flush=True,
            )
        if i + 1 < getattr(a, "count", 1):
            time.sleep(a.minutes * 60)


def cli():
    os.umask(0o077)
    try:
        main()
    except FileExistsError:
        sys.exit("文件或提交记录已存在，拒绝覆盖")
    except (ValueError, FileNotFoundError) as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as e:
        sys.exit(
            type(e).__name__
            + "，操作中止。请核对专用窗口、报表列名和网页状态，上传后不要重复提交。"
        )
