# -*- coding: utf-8 -*-
"""
分公司检查动态看板生成器
数据来源：草料二维码 RDS
  动态检查 = table_d93 现场巡查记录      （字段：所属单位_3730135）
  静态检查 = table_d98 重点区域和项目检查（字段：所属单位_3730134）
  隐患排查 = table_d91 隐患排查和整改    （字段：隐患部门_3468055）
  随手拍   = table_d67 全员随手拍        （字段：隐患部门_3336121）
输出：自包含 HTML（无外部依赖，可离线/内网打开）
"""
import datetime
import json
import os
import re
import sys

import pymysql

HOST = "rm-bp1m4fy8d66u3c6xmbo.mysql.rds.aliyuncs.com"
PORT = 3306
USER = "cli_9677100"
DBNAME = "cli_9677100"
START = "2025-01-01"          # 统计起点
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "分公司检查统计仪表盘.html")

SOURCES = [
    ("dynamic", "table_d93", "所属单位_3730135", "动态检查"),
    ("static", "table_d98", "所属单位_3730134", "静态检查"),
    ("hazard", "table_d91", "隐患部门_3468055", "隐患排查"),
    ("snap", "table_d67", "隐患部门_3336121", "随手拍"),
]

# 单位名称归一化
ALIAS = [
    (r"^生产业务部.*|^现场指挥中心.*", "生产业务部"),
    (r"^管理公司（长合）$", "管理公司（长合）"),
    (r"^管理公司（港荣）$", "管理公司（港荣）"),
    (r"^管理公司（长合、港荣）$", "管理公司（长合、港荣）"),
]


def norm_unit(u):
    u = (u or "").strip()
    if not u:
        return "未标注"
    for pat, target in ALIAS:
        if re.match(pat, u):
            return target
    return u


def connect():
    pwd = os.environ.get("DB_PASSWORD") or os.environ.get("CLI_DB_PASS")
    if not pwd:
        sys.exit("缺少环境变量 DB_PASSWORD")
    return pymysql.connect(host=HOST, port=PORT, user=USER, password=pwd,
                           database=DBNAME, charset="utf8mb4",
                           connect_timeout=20, read_timeout=300,
                           cursorclass=pymysql.cursors.DictCursor)


def build_data():
    conn = connect()
    cur = conn.cursor()
    months = set()
    data = {}
    for key, table, col, label in SOURCES:
        cur.execute(
            f"SELECT DATE_FORMAT(`记录时间`,'%%Y-%%m') m, `{col}` u, COUNT(*) n "
            f"FROM `{table}` WHERE `记录时间` >= %s GROUP BY m, u",
            (START,),
        )
        for r in cur.fetchall():
            m, u, n = r["m"], norm_unit(r["u"]), int(r["n"])
            if not m:
                continue
            months.add(m)
            data.setdefault(u, {}).setdefault(key, {})
            data[u][key][m] = data[u][key].get(m, 0) + n
    conn.close()

    months = sorted(months)
    units = sorted(data.keys(), key=lambda u: -sum(sum(v.values()) for v in data[u].values()))
    return {
        "months": months,
        "units": units,
        "series": data,
        "generated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "start": START,
    }


HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>分公司检查动态看板</title>
<style>
  :root{
    --bg:#f5f7fb; --card:#fff; --line:#e6edf5; --text:#1f2d3d; --sub:#6b7a90;
    --c1:#1a73e8; --c2:#00a67e; --c3:#f2994a; --c4:#9b59b6;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);
       font-family:"Microsoft YaHei","PingFang SC",system-ui,sans-serif}
  .wrap{max-width:1280px;margin:0 auto;padding:24px 20px 48px}
  header{display:flex;flex-wrap:wrap;align-items:baseline;gap:12px;margin-bottom:18px}
  h1{font-size:24px;margin:0;font-weight:600}
  .meta{color:var(--sub);font-size:13px}
  .tabs{margin-left:auto;display:flex;gap:6px;background:#e9eef6;padding:4px;border-radius:10px}
  .tabs button{border:0;background:transparent;padding:7px 16px;border-radius:8px;
               font-size:13px;color:#4b5b70;cursor:pointer;font-family:inherit}
  .tabs button.on{background:#fff;color:var(--c1);font-weight:600;box-shadow:0 1px 3px rgba(0,0,0,.08)}
  .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;margin-bottom:18px}
  .kpi{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
  .kpi .lab{color:var(--sub);font-size:13px;margin-bottom:8px}
  .kpi .val{font-size:28px;font-weight:700;line-height:1}
  .kpi .unit{font-size:13px;color:var(--sub);font-weight:400;margin-left:4px}
  .kpi.a{border-top:3px solid var(--c1)} .kpi.a .val{color:var(--c1)}
  .kpi.b{border-top:3px solid var(--c2)} .kpi.b .val{color:var(--c2)}
  .kpi.c{border-top:3px solid var(--c3)} .kpi.c .val{color:var(--c3)}
  .kpi.d{border-top:3px solid var(--c4)} .kpi.d .val{color:var(--c4)}
  .panel{background:var(--card);border:1px solid var(--line);border-radius:14px;
         padding:18px 20px;margin-bottom:18px;overflow:hidden}
  .panel h2{font-size:16px;margin:0 0 14px;font-weight:600}
  table{width:100%;border-collapse:collapse;font-size:14px}
  th,td{padding:10px 8px;text-align:right;border-bottom:1px solid #f0f4f9}
  th:first-child,td:first-child{text-align:left}
  th{color:var(--sub);font-weight:500;font-size:13px;background:#fafcff}
  tbody tr:hover{background:#f7fbff}
  .num{font-variant-numeric:tabular-nums}
  .bar{height:8px;border-radius:4px;background:#eef3f9;position:relative;min-width:90px}
  .bar i{position:absolute;left:0;top:0;bottom:0;border-radius:4px;background:var(--c1)}
  .tag{display:inline-block;padding:2px 8px;border-radius:20px;font-size:12px;background:#eef5fd;color:#3b7dc4}
  .trend{display:flex;align-items:flex-end;gap:10px;height:180px;padding-top:10px;overflow-x:auto}
  .col{flex:0 0 46px;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%}
  .stack{display:flex;flex-direction:column-reverse;justify-content:flex-start;width:26px;height:100%}
  .stack span{display:block;width:100%}
  .stack .s1{background:var(--c1)} .stack .s2{background:var(--c2)}
  .stack .s3{background:var(--c3)} .stack .s4{background:var(--c4)}
  .col .m{font-size:11px;color:var(--sub);margin-top:6px;white-space:nowrap;transform:rotate(-45deg);transform-origin:center}
  .legend{display:flex;gap:16px;font-size:12px;color:var(--sub);margin-top:10px}
  .legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}
  footer{color:#93a1b3;font-size:12px;margin-top:8px}
  .empty{padding:30px;text-align:center;color:var(--sub)}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>分公司检查动态看板</h1>
    <span class="meta" id="meta"></span>
    <div class="tabs">
      <button data-r="month" class="on">本月</button>
      <button data-r="quarter">本季度</button>
      <button data-r="year">本年</button>
      <button data-r="all">全部</button>
    </div>
  </header>

  <div class="kpis">
    <div class="kpi a"><div class="lab">动态检查（现场巡查）</div><div class="val" id="k1">-<span class="unit">次</span></div></div>
    <div class="kpi b"><div class="lab">静态检查（重点区域）</div><div class="val" id="k2">-<span class="unit">次</span></div></div>
    <div class="kpi c"><div class="lab">隐患排查（安管）</div><div class="val" id="k3">-<span class="unit">次</span></div></div>
    <div class="kpi d"><div class="lab">全员随手拍</div><div class="val" id="k4">-<span class="unit">次</span></div></div>
  </div>

  <div class="panel">
    <h2>各分公司检查量对比</h2>
    <table>
      <thead><tr>
        <th>单位</th><th>动态检查</th><th>静态检查</th><th>隐患排查</th><th>随手拍</th><th>合计</th><th style="width:22%">占比</th>
      </tr></thead>
      <tbody id="tbody"></tbody>
    </table>
    <div class="empty" id="empty" style="display:none">该时间段暂无数据</div>
  </div>

  <div class="panel">
    <h2>月度趋势</h2>
    <div class="trend" id="trend"></div>
    <div class="legend">
      <span><i style="background:var(--c1)"></i>动态检查</span>
      <span><i style="background:var(--c2)"></i>静态检查</span>
      <span><i style="background:var(--c3)"></i>隐患排查</span>
      <span><i style="background:var(--c4)"></i>随手拍</span>
    </div>
  </div>

  <footer>数据来源：草料二维码表单（D93 / D98 / D91 / D67）· 只读统计，不含个人信息</footer>
</div>

<script>
const DATA = __DATA__;
const TYPES = [["dynamic","动态检查"],["static","静态检查"],["hazard","隐患排查"],["snap","随手拍"]];

function monthsInRange(range){
  const ms = DATA.months;
  if(!ms.length) return [];
  const last = ms[ms.length-1];
  const [ly,lm] = last.split("-").map(Number);
  if(range==="month") return [last];
  if(range==="quarter"){
    const q = Math.floor((lm-1)/3);
    return ms.filter(m=>{const [y,mm]=m.split("-").map(Number);return y===ly && Math.floor((mm-1)/3)===q;});
  }
  if(range==="year") return ms.filter(m=>m.startsWith(String(ly)));
  return ms.slice();
}

function sumFor(unit, type, months){
  const s = DATA.series[unit]?.[type] || {};
  return months.reduce((a,m)=>a+(s[m]||0),0);
}

function render(range){
  const months = monthsInRange(range);
  const rows = DATA.units.map(u=>{
    const v = TYPES.map(([t])=>sumFor(u,t,months));
    return {u, v, total: v.reduce((a,b)=>a+b,0)};
  }).filter(r=>r.total>0).sort((a,b)=>b.total-a.total);

  const totals = TYPES.map((_,i)=>rows.reduce((a,r)=>a+r.v[i],0));
  ["k1","k2","k3","k4"].forEach((id,i)=>{document.getElementById(id).innerHTML = totals[i].toLocaleString() + '<span class="unit">次</span>';});

  const tbody = document.getElementById("tbody");
  const empty = document.getElementById("empty");
  tbody.innerHTML = "";
  if(!rows.length){ empty.style.display="block"; }
  else {
    empty.style.display="none";
    const max = Math.max(...rows.map(r=>r.total)) || 1;
    const grand = rows.reduce((a,r)=>a+r.total,0) || 1;
    rows.forEach(r=>{
      const tr = document.createElement("tr");
      tr.innerHTML = `<td><span class="tag">${r.u}</span></td>`
        + r.v.map(x=>`<td class="num">${x.toLocaleString()}</td>`).join("")
        + `<td class="num"><b>${r.total.toLocaleString()}</b></td>`
        + `<td><div class="bar"><i style="width:${(r.total/max*100).toFixed(1)}%"></i></div></td>`;
      tbody.appendChild(tr);
    });
    const tr = document.createElement("tr");
    tr.style.fontWeight = "600";
    tr.innerHTML = `<td>合计</td>` + totals.map(x=>`<td class="num">${x.toLocaleString()}</td>`).join("")
      + `<td class="num">${grand.toLocaleString()}</td><td></td>`;
    tbody.appendChild(tr);
  }

  // 月度趋势（按月汇总全部单位）
  const trend = document.getElementById("trend");
  trend.innerHTML = "";
  const ms = months.length ? months : [];
  const allTotals = ms.map(m=>TYPES.map(([t])=>{
    return DATA.units.reduce((a,u)=>a+((DATA.series[u]?.[t]?.[m])||0),0);
  }));
  const maxV = Math.max(1, ...allTotals.map(v=>v.reduce((a,b)=>a+b,0)));
  ms.forEach((m,i)=>{
    const vals = allTotals[i];
    const col = document.createElement("div");
    col.className = "col";
    const stack = document.createElement("div");
    stack.className = "stack";
    vals.forEach((v,j)=>{
      const s = document.createElement("span");
      s.className = "s"+(j+1);
      s.style.height = (v/maxV*100)+"%";
      s.title = `${m} ${TYPES[j][1]}：${v}`;
      stack.appendChild(s);
    });
    const lab = document.createElement("div");
    lab.className = "m";
    lab.textContent = m.slice(2);
    col.appendChild(stack); col.appendChild(lab);
    trend.appendChild(col);
  });
}

document.querySelectorAll(".tabs button").forEach(b=>{
  b.onclick = ()=>{
    document.querySelectorAll(".tabs button").forEach(x=>x.classList.remove("on"));
    b.classList.add("on");
    render(b.dataset.r);
  };
});

document.getElementById("meta").textContent =
  `数据截至 ${DATA.generated} · 统计区间自 ${DATA.start}`;
render("month");
</script>
</body>
</html>
"""


def main():
    data = build_data()
    html = HTML.replace("__DATA__", json.dumps(data, ensure_ascii=False))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    total = sum(sum(sum(v.values()) for v in u.values()) for u in data["series"].values())
    print(f"OK 生成: {OUT}")
    print(f"单位 {len(data['units'])} 个，月份 {len(data['months'])} 个，记录合计 {total} 条")
    print("单位列表: " + "、".join(data["units"]))


if __name__ == "__main__":
    main()
