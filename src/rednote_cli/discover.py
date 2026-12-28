import re
import time
from urllib.parse import quote


def search(client, keyword, limit, sort_likes):
    keyword = keyword.strip()
    if not keyword:
        raise ValueError("请输入关键词")
    client._navigate(
        "https://www.xiaohongshu.com/search_result?keyword="
        + quote(keyword, safe="")
        + "&source=web_search_result_notes"
    )
    for _ in range(24):
        data = client._evaluate("""(() => {
         if(location.origin!=='https://www.xiaohongshu.com'||location.pathname!='/search_result')return [];
         return [...document.querySelectorAll('section.note-item')].map(e=>{
          const txt=s=>e.querySelector(s)?.innerText.trim()||'';
          return {title:txt('.title'),author:txt('.author .name,.author-wrapper .name,.name'),date:txt('.time,.date'),likes:txt('.like-wrapper .count'),video:!!e.querySelector('.play-icon'),path:e.querySelector('a[href*="/explore/"],a[href*="/search_result/"]')?.pathname||''}
         })
        })()""")
        if any(x["title"] and x["author"] for x in data):
            break
        time.sleep(0.25)
    unique = {}
    for item in data:
        match = re.fullmatch(r"/(?:search_result|explore)/([a-fA-F0-9]{24})", item.pop("path"))
        if match and item["title"]:
            unique[match[1]] = dict(id=match[1], **item)
    if not unique:
        raise ValueError("没有读到搜索卡片，请在专用浏览器检查关键词、登录或验证提示")
    results = list(unique.values())

    def likes(row):
        m = re.fullmatch(
            r"([0-9]+(?:[.][0-9]+)?)(万|千|亿)?[+]?", row["likes"].replace(",", "")
        )
        return (
            float(m[1]) * {None: 1, "万": 10000, "千": 1000, "亿": 100000000}[m[2]] if m else -1
        )

    if sort_likes:
        results.sort(key=likes, reverse=True)
    return dict(keyword=keyword, loaded=len(results), results=results[:limit])
