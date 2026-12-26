"""Theme CSS and small HTML blocks."""
import html

import streamlit as st

CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Inter:wght@400;600&display=swap');
.stApp p,.stApp li,.stApp label{font-family:Inter,sans-serif}
h1,h2,h3,.num{font-family:'Barlow Condensed',sans-serif!important}
.card{background:#191C22;border-left:4px solid #D20515;border-radius:6px;padding:14px 18px;margin-bottom:12px;animation:in .5s ease-out}
.num{font-size:2.1rem;font-weight:700}.sub{color:#A1A1AA;font-size:.85rem}
.limits{border:1px solid #B7791F;background:#211B10;border-radius:8px;padding:8px 22px;animation:in .5s ease-out}
.limits h3{color:#F6AD37}
.bar{display:flex;height:46px;border-radius:6px;overflow:hidden;animation:fill .9s ease-out}
.bar div{display:flex;align-items:center;justify-content:center;font-weight:600;white-space:nowrap;overflow:hidden}
.chip{display:inline-block;width:34px;line-height:34px;text-align:center;border-radius:6px;margin-right:6px;font-weight:600}
@keyframes in{from{opacity:0;transform:translateY(8px)}}
@keyframes fill{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
</style>"""


def card(title, value, note=""):
    st.markdown(f'<div class="card"><div class="sub">{html.escape(title)}</div><div class="num">'
                f'{html.escape(str(value))}</div><div class="sub">{html.escape(note)}</div></div>',
                unsafe_allow_html=True)


def chart(fig, height=420):
    fig.update_layout(height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font_family="Inter", margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig, width="stretch")
