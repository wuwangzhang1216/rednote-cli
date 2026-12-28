import hashlib
import re
import time


def read_table(client, pages):
    rows = []
    last = None
    for page in range(1, pages + 1):
        for _ in range(40):
            table, footer = client._evaluate(
                """[Array.from(document.querySelectorAll('tr')).filter(r=>r.offsetWidth).map(r=>Array.from(r.cells,c=>c.innerText.trim())),document.body.innerText.slice(-150)]"""
            )
            if len(table) > 1 and table[1][0] != last and "发布于" in table[1][0]:
                break
            time.sleep(0.25)
        else:
            raise ValueError("看板未显示有效数据，未保存")
        headers = table[0]
        if not {
            "笔记基础信息",
            "曝光",
            "观看",
            "点赞",
            "收藏",
            "评论",
            "分享",
            "涨粉",
        } <= set(headers):
            raise ValueError("看板列名变化，未保存")
        last = table[1][0]
        for values in table[1:]:
            record = dict(zip(headers, values, strict=True))
            title, sep, date = record.pop("笔记基础信息").rpartition("发布于")
            if not sep or not date.strip():
                raise ValueError("缺少发布时间")
            record.pop("操作", None)
            for k, v in record.items():
                if v.replace(",", "").isdigit():
                    record[k] = int(v.replace(",", ""))
            key = hashlib.sha256((date.strip() + "|" + title.strip()).encode()).hexdigest()[:20]
            rows.append(
                dict(
                    _id="local-" + key,
                    标题=title.strip(),
                    发布时间=date.strip(),
                    **record,
                )
            )
        m = re.search(r"共\s*([\d,]+)\s*条", footer)
        if page == pages or (m and len(rows) >= int(m[1].replace(",", ""))):
            break
        if not client._evaluate(
            """(()=>{const n=[...document.querySelectorAll('[class*=pagination] li,[class*=pagination] button,[class*=pagination] a')].find(e=>e.offsetWidth&&e.innerText.trim()==='%d');if(!n)return false;n.click();return true})()"""
            % (page + 1)
        ):
            raise ValueError("未找到下一页，请核对看板页数")
    return rows
