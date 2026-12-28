"""Single video submission via visible Creator controls, with a local duplicate guard."""

import base64
import contextlib
import hashlib
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def wait(probe, reason, seconds=10):
    end = time.monotonic() + seconds
    while True:
        result = probe()
        if result:
            return result
        if time.monotonic() > end:
            raise ValueError(reason)
        time.sleep(0.25)


def js(s):
    return json.dumps(s, ensure_ascii=False)


def options(p):
    g = p.add_mutually_exclusive_group()
    g.add_argument("--fill", action="store_true", help="仅上传并填写标题正文")
    g.add_argument("--prepare", action="store_true", help="填写所有设置，不提交")
    g.add_argument(
        "--submit",
        action="store_true",
        help="实际提交一次，须提供账号、可见性及确认标题",
    )
    p.add_argument("--creator", help="页面显示的准确昵称")
    p.add_argument("--confirm-title")
    p.add_argument("--visibility", choices=["private", "public"])
    p.add_argument("--ai", action="store_true", help="笔记含AI合成内容")
    p.add_argument("--topic", action="append", help="准确话题名，可重复，默认使用文案末尾话题")
    p.add_argument("--location", help="精确地点名")
    p.add_argument("--city", help="地点所在城市，如上海")


def plan(a, info):
    require(
        a.creator and a.visibility,
        "请明确传入 --creator 和 --visibility private 或 public",
    )
    require(
        not a.submit or a.confirm_title == info["title"],
        "--confirm-title 必须与预览标题完全一致",
    )
    require(bool(a.city) == bool(a.location), "地点须同时提供 --location 和 --city")
    topics = list(dict.fromkeys(t.lstrip("#") for t in (a.topic or info["tags"])))
    require(
        len(topics) <= 10 and all(re.fullmatch(r"[^#\s]+", t) for t in topics),
        "请检查话题名和数量",
    )
    body = re.sub(r"(?<!\S)#[^#\s]+", "", info["content"]).strip()
    require(
        body
        and len(info["title"]) <= 20
        and len(body) + sum(len(t) + 2 for t in topics) <= 1000,
        "标题或正文长度不合适，正文需有非话题文字",
    )
    return {**info, "content": body, "tags": topics}


class Editor:
    def __init__(self, c):
        self.c = c
        self.j = c._evaluate

    def text(self, s):
        return self.j(f"document.querySelector({js(s)})?.innerText.trim()||''")

    def click(self, sel):
        point = self.j(
            f"""(()=>{{const e=document.querySelector({js(sel)});if(!e)return null;e.scrollIntoView({{block:'center'}});const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}})()"""
        )
        require(point, "缺少控件 " + sel)
        self.mouse(*point)
        time.sleep(0.45)

    def mouse(self, x, y):
        for m in ["mousePressed", "mouseReleased"]:
            self.c._send(
                "Input.dispatchMouseEvent",
                dict(type=m, x=x, y=y, button="left", clickCount=1),
            )

    def select(self, sel, name):
        if self.text(sel) == name:
            return
        self.click(sel + " .d-select")
        wait(
            lambda: self.j(
                f"""(()=>{{const el=[...document.querySelectorAll('body *')].reverse().find(e=>e.offsetWidth&&e.innerText?.trim()==={js(name)}&&!e.closest('.ProseMirror,.preview-new'));if(!el)return false;el.click();return true}})()"""
            ),
            "未找到选项 " + name,
            4,
        )
        wait(lambda: self.text(sel) == name, "选项回读不符 " + name, 4)

    def identity(self, a):
        require(
            self.j("location.origin") == "https://creator.xiaohongshu.com"
            and self.j('document.body.innerText.split("\\n").slice(0,4)').count(a.creator) == 1,
            "账号或创作平台不符",
        )

    def location(self, a):
        self.click(".address-card-select .d-select")
        require(
            self.j("!!document.activeElement.closest('.address-card-select')"),
            "未聚焦地点",
        )
        self.c._send("Input.insertText", dict(text=a.city + a.location))
        time.sleep(1.3)
        query = (
            """[...document.querySelectorAll('.option-item')].filter(e=>e.offsetWidth&&e.querySelector('.option-name')?.innerText.trim()===%s&&e.querySelector('.option-subname')?.innerText.trim().startsWith(%s))"""
            % (js(a.location), js(a.city))
        )
        addr = wait(
            lambda: self.j(
                "(()=>{const es="
                + query
                + ";if(es.length!==1)return null;const addr=es[0].innerText;es[0].click();return addr})()"
            ),
            "找不到唯一的同城同名地点",
            6,
        )
        wait(lambda: self.text(".address-card-select") == a.location, "地点未生效")
        return addr

    def cover(self, path):
        old = self.j("document.querySelector('.cover .default')?.style.backgroundImage")
        require(old, "无法确认默认封面")
        self.j("document.querySelector('.cover-edit-entry').click()")
        node = wait(
            lambda: self.c._query_node_id('input[type=file][accept*="image"]'),
            "封面输入框不可用",
            16,
        )
        time.sleep(1)
        self.c._send("DOM.setFileInputFiles", dict(nodeId=node, files=[path]))
        time.sleep(2)
        wait(
            lambda: self.j(
                """(()=>{const b=[...document.querySelectorAll('button')].find(e=>e.offsetWidth&&e.innerText.trim()==='完成'&&!e.disabled);if(!b)return false;b.click();return true})()"""
            ),
            "未找到封面完成按钮",
        )

        def changed():
            new = self.j("document.querySelector('.cover .default')?.style.backgroundImage")
            return (
                new
                if new
                and new != old
                and "url(" in new
                and not self.j("document.body.innerText.includes('获取封面建议')")
                else None
            )

        return wait(changed, "自定义封面未回读，未提交", 45)

    def topic(self, t):
        self.j(
            """(()=>{let e=document.querySelector('.ProseMirror');e.focus();let r=document.createRange();r.selectNodeContents(e);r.collapse(false);let s=window.getSelection();s.removeAllRanges();s.addRange(r)})()"""
        )
        self.c._send("Input.insertText", dict(text=" #"))
        time.sleep(0.35)
        self.c._send("Input.insertText", dict(text=t))

        def match():
            return self.j(
                """(()=>{const e=[...document.querySelectorAll('.item .name')].find(e=>e.offsetWidth&&e.innerText.trim()===%s);if(!e)return null;e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()"""
                % js("#" + t)
            )

        self.mouse(*wait(match, "没有精确匹配的话题 " + t))
        wait(lambda: t in self.topics(), "话题关联失败 " + t, 4)

    def topics(self):
        return self.j(
            """[...document.querySelectorAll('.ProseMirror a.tiptap-topic')].map(e=>{const t=JSON.parse(e.dataset.topic);return t.id?t.name:null})"""
        )

    def verify(self, a, info, cover):
        self.identity(a)
        require(
            self.text(".permission-card-select") == PERMS[a.visibility],
            "可见性不符，已阻止提交",
        )
        require(self.text(".preview-new .name") == Path(info["video"]).name, "视频已变更")
        require(
            self.text(".declaration-control")
            == ("笔记含AI合成内容" if a.ai else "添加内容类型声明"),
            "内容类型声明不符",
        )
        require(self.text(".address-card-select") == (a.location or "添加地点"), "地点不符")
        require(self.topics() == info["tags"], "话题列表不符")
        require(
            self.j("document.querySelector('.cover .default')?.style.backgroundImage") == cover,
            "封面变化",
        )
        require(
            self.j("""document.querySelector('input[placeholder*="标题"]')?.value""")
            == info["title"],
            "标题变化",
        )
        body = self.j(
            """(()=>{const e=document.querySelector('.ProseMirror').cloneNode(true);e.querySelectorAll('a.tiptap-topic').forEach(n=>n.remove());return e.textContent})()"""
        )
        require("".join(body.split()) == "".join(info["content"].split()), "正文回读不一致")
        require(
            self.j(
                """!!document.querySelector('xhs-publish-btn[submit-text="发布"][submit-disabled="false"][submit-loading="false"]')"""
            ),
            "提交按钮状态不符",
        )

    def button(self):
        matches = [
            n
            for n in self.c._send("Accessibility.getFullAXTree")["nodes"]
            if n.get("role", {}).get("value") == "button"
            and n.get("name", {}).get("value") == "发布"
        ]
        require(len(matches) == 1, "找不到唯一发布按钮")
        box = self.c._send(
            "DOM.getBoxModel", dict(backendNodeId=matches[0]["backendDOMNodeId"])
        )["model"]["border"]
        pt = [sum(box[i::2]) / 4 for i in [0, 1]]
        require(
            self.j('document.elementFromPoint(%s,%s)?.tagName==="XHS-PUBLISH-BTN"' % tuple(pt)),
            "发布按钮被遮挡",
        )
        return pt


PERMS = {"private": "仅自己可见", "public": "公开可见"}


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def sign(text):
    return hashlib.sha256(text.encode()).hexdigest()


def run(a, info, base, call, tab, backend, connect, fill, signed):
    info = plan(a, info)
    video = digest(info["video"])
    root = base / "submissions" / sign(a.creator + video)
    root.mkdir(parents=True, exist_ok=True)
    lock = root / "attempt.json"
    require(not lock.exists(), "这条视频已有提交尝试，请先查笔记管理和记录 " + str(root))
    key = sign(
        json.dumps(
            [
                info,
                digest(info["cover"]),
                a.creator,
                a.visibility,
                a.ai,
                a.location,
                a.city,
            ],
            sort_keys=True,
        )
    )
    state = root / (key + ".json")
    if a.submit and not state.exists() and any(root.glob("*.json")):
        raise ValueError("与已准备的设置不一致，请先重新 --prepare")
    if a.submit and state.exists():
        record = json.loads(state.read_text())
        tid = record["tab"]
        target = next(
            (
                t
                for t in call("list").json()
                if t["id"] == tid
                and t["url"].startswith("https://creator.xiaohongshu.com/publish/")
            ),
            None,
        )
        require(
            target and target["webSocketDebuggerUrl"].startswith("ws://127.0.0.1:"),
            "准备页已关闭，请重新 --prepare",
        )
        c = backend.XiaohongshuPublisher()
        c.ws = connect(target["webSocketDebuggerUrl"], proxy=None)
        ed = Editor(c)
        cover = ed.j("document.querySelector('.cover .default')?.style.backgroundImage")
        require(cover and sign(cover) == record["cover_hash"], "封面与准备记录不一致")
    else:
        c, tid = tab(call)
        ed = Editor(c)
        c._navigate(backend.XHS_CREATOR_URL)
        require(signed(c), "请先登录")
        ed.identity(a)
        fill(c, info)
        ed.select(".permission-card-select", PERMS[a.visibility])
        if a.ai:
            ed.select(".declaration-control", "笔记含AI合成内容")
        addr = ed.location(a) if a.location else None
        cover = ed.cover(info["cover"])
        for t in info["tags"]:
            ed.topic(t)
        time.sleep(1)
        record = dict(
            creator=a.creator,
            title=info["title"],
            video_sha256=video,
            visibility=PERMS[a.visibility],
            ai=a.ai,
            location=addr,
            topics=info["tags"],
            tab=tid,
            cover_hash=sign(cover),
            uploaded=True,
            cover_applied=True,
            submitted=False,
            receipt=str(root),
        )
    try:
        ed.verify(a, info, cover)
        point = ed.button()
        (root / "editor.jpg").write_bytes(
            base64.b64decode(
                c._send("Page.captureScreenshot", {"format": "jpeg", "quality": 85})["data"]
            )
        )
        state.write_text(json.dumps(record, ensure_ascii=False, indent=2))
        if a.submit:
            ed.verify(a, info, cover)
            point = ed.button()
            with lock.open("x") as f:
                json.dump(
                    dict(
                        title=info["title"],
                        time=datetime.now(UTC).isoformat(),
                        visibility=a.visibility,
                    ),
                    f,
                    ensure_ascii=False,
                )
            ed.mouse(*point)
            record["submitted"] = None
            record["status"] = "已点击，结果待核对，禁止重试"
            for _ in range(32):
                time.sleep(0.4)
                try:
                    msg = ed.j("document.body.innerText")
                except Exception:
                    continue
                if any(t in msg.splitlines() for t in ("发布成功", "提交成功")) and not ed.j(
                    "!!document.querySelector('.ProseMirror')"
                ):
                    record.update(submitted=True, status="平台提示提交成功")
                    (root / "result.jpg").write_bytes(
                        base64.b64decode(
                            c._send(
                                "Page.captureScreenshot",
                                {"format": "jpeg", "quality": 82},
                            )["data"]
                        )
                    )
                    break
            try:
                record["manager"] = lookup(
                    call, tab, a.creator, info["title"], root / "manager.jpg"
                )
            except Exception:
                record["manager"] = None
            (root / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
        return {k: v for k, v in record.items() if k not in ("tab", "cover_hash")}
    finally:
        c.disconnect()


def lookup(call, tab, creator, title, shot=None):
    c, tid = tab(call)
    try:
        c._navigate("https://creator.xiaohongshu.com/new/note-manager")
        require(
            c._evaluate('document.body.innerText.split("\\n").slice(0,4)').count(creator) == 1,
            "未确认账号，检查登录",
        )
        rows = wait(
            lambda: c._evaluate(
                """Array.from(document.querySelectorAll('.note-card')).filter(e=>e.offsetWidth && e.querySelector('.note-card__title')?.innerText.trim()===%s).map(e=>e.innerText)"""
                % js(title)
            ),
            "当前加载范围未找到该标题，不代表提交失败，请勿重发",
            7,
        )
        require(len(rows) == 1, "同名笔记不唯一，请手动核对")
        lines = rows[0].splitlines()
        status = next(
            (
                x
                for x in lines
                if x in ["审核中", "未通过", "已发布", "审核未通过", "审核不通过", "已下架"]
            ),
            "列表未显示审核标记",
        )
        if shot:
            c._evaluate(
                """Array.from(document.querySelectorAll('.note-card__title')).find(e=>e.innerText.trim()===%s).closest('.note-card').scrollIntoView({block:'center'})"""
                % js(title)
            )
            time.sleep(0.45)
            shot.write_bytes(
                base64.b64decode(
                    c._send("Page.captureScreenshot", {"format": "jpeg", "quality": 85})["data"]
                )
            )
        return dict(
            creator=creator,
            title=title,
            visibility=next((x for x in lines if x in PERMS.values()), "未标注"),
            review=status,
            platform_time=next((x for x in lines if re.match(r"^\d{4}-\d\d-\d\d ", x)), None),
            checked=datetime.now(UTC).isoformat(),
        )
    finally:
        c.disconnect()
        with contextlib.suppress(Exception):
            call("close/" + tid)
