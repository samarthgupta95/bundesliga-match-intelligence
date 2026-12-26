"""Theme, HTML building blocks and chart styling."""
import base64
import html
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).resolve().parents[1] / "assets"
RED, BLUE, GREY, AMBER, GREEN = "#E30613", "#4C8DFF", "#6B7080", "#F6AD37", "#22A565"

CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap');
.stApp{background:#0B0C10}.stApp p,.stApp li,.stApp label,.stApp td,.stApp th{font-family:Inter,sans-serif}
.block-container{max-width:1320px;padding-top:2.2rem}
[data-testid="stSidebar"]{background:#111319;border-right:1px solid #23262F}
h1,h2,h3,.cond{font-family:'Barlow Condensed','Arial Narrow',sans-serif!important}
.hero{display:flex;justify-content:space-between;align-items:center;gap:24px;padding:30px 36px;border-radius:18px;border:1px solid #262A34;margin-bottom:18px;background:linear-gradient(112deg,#14161D 0 62%,#E30613 62% 63.5%,#14161D 63.5% 65%,#3A0A10 65% 100%)}
.hero h1{font-size:3rem;font-weight:800;margin:0;padding:0;line-height:1.05;color:#fff}.hero p{color:#B9BDC9;margin:8px 0 14px;max-width:620px}
.hero img{height:104px;border-radius:12px;box-shadow:0 8px 30px #0008}
.pill{display:inline-block;border:1px solid #30343F;background:#ffffff0a;border-radius:99px;padding:4px 13px;margin:0 8px 4px 0;font-size:.8rem;color:#DADDE5}
.sec{font-family:'Barlow Condensed','Arial Narrow',sans-serif;font-size:1.55rem;font-weight:700;margin:22px 0 0;color:#fff}.cap{color:#8C91A0;font-size:.87rem;margin-bottom:12px}
.grid{display:grid;grid-template-columns:repeat(var(--c),minmax(0,1fr));gap:14px;margin-bottom:14px}
@media(max-width:900px){.grid{grid-template-columns:1fr}.hero img{display:none}}
.kpi,.fc{background:#14161D;border:1px solid #262A34;border-radius:14px;animation:in .5s ease-out}
.kpi{border-top:3px solid var(--a);padding:14px 18px}.kpi .l{font-size:.78rem;color:#9AA0AE}.kpi .v{font-family:'Barlow Condensed','Arial Narrow',sans-serif;font-size:2.3rem;font-weight:700;line-height:1.15;color:#fff;overflow-wrap:anywhere}.kpi .s{font-size:.77rem;color:#7F8492}
.fc{padding:20px 22px;display:flex;flex-direction:column}.fc .t{font-size:.76rem;font-weight:700;color:var(--a)}.fc h4{margin:6px 0 8px;padding:0;font-size:1.1rem;color:#fff}
.fc p{color:#BDC1CC;font-size:.9rem;line-height:1.6;flex:1}.fc .e{border-top:1px solid #262A34;padding-top:10px;font-size:.8rem;color:#8C91A0}.fc b,.lim b{color:#fff}
.lim{border:1px solid #F6AD3766;background:linear-gradient(#F6AD3712,#F6AD3704);border-radius:14px;padding:20px 24px}.lim h4{color:#F6AD37;margin:0 0 8px}.lim li{color:#CDD0D9;font-size:.88rem;line-height:1.55;margin-bottom:8px}
.tbl{width:100%;border-collapse:collapse;background:#14161D;border-radius:14px;overflow:hidden;font-size:.9rem;font-variant-numeric:tabular-nums}
.tbl th{color:#8C91A0;font-weight:600;font-size:.76rem;text-align:center;padding:10px 6px;border:0;border-bottom:1px solid #2B2F3A}
.tbl td{padding:8px 6px;text-align:center;border:0;border-bottom:1px solid #20232C}.tbl .n{text-align:left;font-weight:600}.tbl tr:hover td{background:#1B1E27}.tbl tr.hl td{background:#E306132b}
.pos{border-left:4px solid var(--z)!important}
.chip{display:inline-block;width:21px;line-height:21px;border-radius:5px;margin:0 2px;font-size:.7rem;font-weight:700;text-align:center;color:#fff}
.vs{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;text-align:center;background:linear-gradient(100deg,#3A0A10,#14161D 45% 55%,#0D1D3A);border:1px solid #262A34;border-radius:18px;padding:22px;margin-bottom:12px}
.vs .team{font-family:'Barlow Condensed','Arial Narrow',sans-serif;font-size:2rem;font-weight:700}.vs .mid{font-family:'Barlow Condensed','Arial Narrow',sans-serif;font-size:1.4rem;color:#8C91A0;padding:0 18px}
.bar{display:flex;height:42px;border-radius:10px;overflow:hidden;animation:fill .9s ease-out;margin-bottom:8px}.bar div{display:flex;align-items:center;justify-content:center;font-weight:700;white-space:nowrap;overflow:hidden}
@keyframes in{from{opacity:0;transform:translateY(8px)}}@keyframes fill{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0)}}
@media(prefers-reduced-motion:reduce){*{animation:none!important}}
</style>"""


def md(s):
    st.markdown(s, unsafe_allow_html=True)


def esc(s):
    return html.escape(str(s))


def hero(title, text, pills, league):
    img = base64.b64encode((ASSETS / f"{league}.png").read_bytes()).decode()
    md(f'<div class="hero"><div><h1>{title}</h1><p>{text}</p>' + "".join(f'<span class="pill">{esc(p)}</span>' for p in pills)
       + f'</div><img src="data:image/png;base64,{img}" alt="league logo"></div>')


def section(title, caption=""):
    md(f'<div class="sec">{title}</div><div class="cap">{caption}</div>')


def kpis(items):
    colors = [RED, BLUE, AMBER, GREEN]
    md(f'<div class="grid" style="--c:{len(items)}">' + "".join(
        f'<div class="kpi" style="--a:{colors[i % 4]}"><div class="l">{esc(label)}</div><div class="v">{esc(v)}</div>'
        f'<div class="s">{esc(s)}</div></div>' for i, (label, v, s) in enumerate(items)) + "</div>")


def cards(items, cols=2):
    """items: (tag, colour, title, body, footer label, footer text)."""
    md(f'<div class="grid" style="--c:{cols}">' + "".join(
        f'<div class="fc" style="--a:{c}"><div class="t">{t}</div><h4>{h}</h4><p>{p}</p><div class="e"><b>{fl}</b> {ft}</div></div>'
        for t, c, h, p, fl, ft in items) + "</div>")


def chips(points):
    style = {3: ("W", GREEN), 1: ("D", GREY), 0: ("L", RED)}
    return "".join(f'<span class="chip" style="background:{style[int(p)][1]}">{style[int(p)][0]}</span>' for p in points)


def chart(fig, height=400, title=None):
    with st.container(border=True):
        if title:
            md(f"<b>{title}</b>")
        fig.update_layout(height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          font=dict(family="Inter", color="#D5D8E0"), margin=dict(l=8, r=8, t=30, b=8),
                          legend=dict(orientation="h", y=1.02, yanchor="bottom", title=None))
        fig.update_xaxes(gridcolor="#20232C", zeroline=False, automargin=True)
        fig.update_yaxes(gridcolor="#20232C", zeroline=False, automargin=True)
        st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})
