"""Auto-generate 'Missions' project cards from the user's PINNED GitHub repos.

Usage: python pinned_cards.py <user> <out_dir> <readme_path>
Writes <out_dir>/pinned-<n>.svg (Sky Dragon light theme, Google Fonts embedded) and rewrites the
README block between <!--PINNED:START--> and <!--PINNED:END--> so links follow the current pins.
Needs GITHUB_TOKEN. Change pins on GitHub -> next workflow run updates the profile.
"""
import base64, html, io, json, os, re, sys, textwrap, urllib.request

S = {"50": "#f0f9ff", "100": "#e0f2fe", "200": "#bae6fd", "300": "#7dd3fc", "400": "#38bdf8",
     "500": "#0ea5e9", "600": "#0284c7", "700": "#0369a1", "800": "#075985"}
INK, RED, RED2 = "#0b2545", "#e11d48", "#fb7185"
DISP, BODY, MONO, HUD = "'Orbitron', sans-serif", "'Space Grotesk', 'Segoe UI', sans-serif", "'JetBrains Mono', Consolas, monospace", "'Rajdhani', 'Segoe UI', sans-serif"
FONTDIR = os.path.join(os.path.dirname(__file__), "..", "fonts")
FONTS = {"Orbitron": ("orbitron-latin-wght-normal.woff2", "400 900"),
         "Space Grotesk": ("space-grotesk-latin-wght-normal.woff2", "300 700"),
         "JetBrains Mono": ("jetbrains-mono-latin-wght-normal.woff2", "100 800"),
         "Rajdhani": ("rajdhani-latin-700-normal.woff2", "700")}


def fetch_pins(user, token):
    q = """query($login:String!){ user(login:$login){ pinnedItems(first:6, types:REPOSITORY){ nodes{ ... on Repository{
      name owner{login} description url homepageUrl stargazerCount forkCount primaryLanguage{name}
      repositoryTopics(first:6){ nodes{ topic{ name } } } } } } } }"""
    req = urllib.request.Request("https://api.github.com/graphql", data=json.dumps({"query": q, "variables": {"login": user}}).encode(),
                                 headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "pinned-cards"})
    data = json.load(urllib.request.urlopen(req))
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return [n for n in data["data"]["user"]["pinnedItems"]["nodes"] if n]


# ------------------------------------------------------------------ fonts
def embed(svg, fams):
    chars = "".join(sorted(set(html.unescape("".join(re.findall(r">([^<>]+)<", svg)))) | set(" 0123456789")))
    faces = []
    for fam in fams:
        fn, wt = FONTS[fam]
        path = os.path.join(FONTDIR, fn)
        try:
            from fontTools import subset
            from fontTools.ttLib import TTFont
            f = TTFont(path)
            o = subset.Options(); o.flavor = "woff2"; o.layout_features = ["*"]; o.name_IDs = []
            s = subset.Subsetter(o); s.populate(text=chars); s.subset(f)
            b = io.BytesIO(); f.flavor = "woff2"; f.save(b); raw = b.getvalue()
        except Exception:
            raw = open(path, "rb").read()
        faces.append(f"@font-face{{font-family:'{fam}';font-weight:{wt};src:url(data:font/woff2;base64,{base64.b64encode(raw).decode()}) format('woff2');}}")
    i = svg.index(">", svg.index("<svg")) + 1
    return svg[:i] + "<style>" + "".join(faces) + "</style>" + svg[i:]


# ------------------------------------------------------------------ drawing
def chamfer(x, y, w, h, c):
    return f"M{x+c},{y} H{x+w-c} L{x+w},{y+c} V{y+h-c} L{x+w-c},{y+h} H{x+c} L{x},{y+h-c} V{y+c} Z"


def esc(t):
    return html.escape(t or "", quote=True)


def pretty(name):
    if re.search(r"[a-z][A-Z]", name) or name.isupper():
        return name.replace("-", " ").replace("_", " ")
    return " ".join(w if w.isupper() else w.capitalize() for w in re.split(r"[-_ ]+", name) if w)


ICONS = [
    (r"heal|ci-?cd|pipeline|docker|jenkins|devops|kube|k8s|deploy|infra|terraform",
     '<path d="M-24 2 H-11 L-5 -13 L2 15 L8 -5 L12 2 H24" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" class="ecg"/>',
     ".ecg { stroke-dasharray: 100; animation: ecg 1.6s linear infinite; } @keyframes ecg { from { stroke-dashoffset: 100 } to { stroke-dashoffset: -100 } }"),
    (r"molec|chem|drug|bio|protein|pharma",
     f'<g class="mol" stroke="#fff" stroke-width="2.4"><line x2="20" y2="-11"/><line x2="-18" y2="-13"/><line x2="4" y2="22"/><circle r="9" fill="#fff" stroke="none"/><circle cx="20" cy="-11" r="5.5" fill="{RED2}" stroke="none"/><circle cx="-18" cy="-13" r="5.5" fill="#fff" stroke="none"/><circle cx="4" cy="22" r="5.5" fill="{S["100"]}" stroke="none"/></g>',
     ".mol { animation: mo 7s linear infinite; } @keyframes mo { to { transform: rotate(360deg) } }"),
    (r"edu|learn|study|school|course|quiz|tutor",
     f'<path d="M-24 -5 L0 -17 L24 -5 L0 7 Z" fill="#fff"/><path d="M-14 0 V10 C-7 17 7 17 14 10 V0 L0 7 Z" fill="{S["100"]}"/><g class="tas"><path d="M20 -3 V12" stroke="{RED2}" stroke-width="2.4"/><circle cx="20" cy="14" r="3.3" fill="{RED2}"/></g>',
     ".tas { animation: ta 2s ease-in-out infinite; transform-origin: 20px -3px; } @keyframes ta { 50% { transform: rotate(16deg) } }"),
    (r"portfolio|website|site|landing|resume|blog",
     '<g fill="none" stroke="#fff" stroke-width="2"><circle r="20"/><g class="glb"><ellipse rx="8" ry="19.5"/></g><path d="M-19 0 H19 M-16 -9 H16 M-16 9 H16"/></g>',
     ".glb { animation: gb 3s ease-in-out infinite; } @keyframes gb { 0%,100% { transform: scaleX(1) } 50% { transform: scaleX(.2) } }"),
    (r"ai|gpt|llm|ml|agent|bot|chat|vision|nlp|gemini|predict|forecast",
     f'<g class="brn"><circle r="7" fill="#fff"/>' + "".join(f'<line x2="{18*__import__("math").cos(a*1.0472):.1f}" y2="{18*__import__("math").sin(a*1.0472):.1f}" stroke="#fff" stroke-width="2"/><circle cx="{18*__import__("math").cos(a*1.0472):.1f}" cy="{18*__import__("math").sin(a*1.0472):.1f}" r="4" fill="{RED2 if a%2 else "#fff"}"/>' for a in range(6)) + '</g>',
     ".brn { animation: br 8s linear infinite; } @keyframes br { to { transform: rotate(360deg) } }"),
]
DEFAULT_ICON = ('<path d="M-8 -11 L-18 0 L-8 11 M8 -11 L18 0 L8 11 M3 -15 L-3 15" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" class="cb"/>',
                ".cb { animation: cb 2.4s ease-in-out infinite; transform-box: fill-box; transform-origin: center; } @keyframes cb { 50% { transform: scale(1.12) } }")


ICON_NAMES = {"devops": 0, "science": 1, "education": 2, "web": 3, "ai": 4}


def pick_icon(repo, name=None):
    if name in ICON_NAMES:
        return ICONS[ICON_NAMES[name]][1:]
    if name == "code":
        return DEFAULT_ICON
    hay = " ".join([repo["name"], repo.get("description") or ""] + [t["topic"]["name"] for t in repo["repositoryTopics"]["nodes"]]).lower()
    for pat, ic, css in ICONS:
        if re.search(pat, hay):
            return ic, css
    return DEFAULT_ICON


def load_overrides(path):
    if not os.path.exists(path):
        return {}
    try:
        import yaml
        data = yaml.safe_load(open(path, encoding="utf-8")) or {}
    except Exception as e:
        print("projects.yml not read:", e)
        return {}
    return {str(k).lower(): (v or {}) for k, v in (data.get("projects") or {}).items()}


def card(repo, ov=None):
    ov = ov or {}
    W, H = 480, 250
    lang = (repo.get("primaryLanguage") or {}).get("name") or "Code"
    topics = [t["topic"]["name"] for t in repo["repositoryTopics"]["nodes"]]
    tag = ov.get("tag") or (f"{lang.upper()} // " + ("PROJECT" if not topics else topics[0].replace("-", " ").upper()))
    title = ov.get("title") or pretty(repo["name"])
    tsize = 22 if len(title) <= 22 else max(15, int(22 * 22 / len(title)))
    desc = ov.get("description") or repo.get("description") or "No description yet — open the repo to explore."
    lines = textwrap.wrap(desc, 40)[:2]
    if len(textwrap.wrap(desc, 40)) > 2:
        lines[1] = lines[1][:37].rstrip() + "..."
    chips = ov.get("chips") or (topics[1:4] if len(topics) > 1 else topics[:3]) or [lang]
    cx, cs = 28, []
    for c in chips:
        w = 22 + len(c) * 8.2
        if cx + w > 330:
            break
        cs.append(f'<g transform="translate({cx} 194)"><path d="{chamfer(0,0,w,28,7)}" fill="{S["50"]}" stroke="{S["300"]}"/><text x="{w/2:.1f}" y="19" class="chip">{esc(c)}</text></g>')
        cx += w + 8
    ic, css = pick_icon(repo, ov.get("icon"))
    stats = f'★ {repo["stargazerCount"]}   ⑂ {repo["forkCount"]}'
    ds = "".join(f'<text x="28" y="{124+i*24}" class="d">{esc(l)}</text>' for i, l in enumerate(lines))
    L, c = 24, 20
    corners = (f'M9,{9+c+L} V{9+c} L{9+c},9 H{9+c+L} M{W-9-c-L},9 H{W-9-c} L{W-9},{9+c} V{9+c+L} '
               f'M{W-9},{H-9-c-L} V{H-9-c} L{W-9-c},{H-9} H{W-9-c-L} M{9+c+L},{H-9} H{9+c} L9,{H-9-c} V{H-9-c-L}')
    d = chamfer(4, 4, W - 8, H - 8, c)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(title)}">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff"/><stop offset=".7" stop-color="{S['50']}"/><stop offset="1" stop-color="{S['100']}"/></linearGradient>
    <linearGradient id="br" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="{H}"><stop offset="0" stop-color="{S['400']}"/><stop offset=".3" stop-color="{S['200']}"/><stop offset=".5" stop-color="{RED2}"/><stop offset=".7" stop-color="{S['200']}"/><stop offset="1" stop-color="{S['400']}"/>
      <animateTransform attributeName="gradientTransform" type="rotate" values="0 {W/2} {H/2};360 {W/2} {H/2}" dur="8s" repeatCount="indefinite"/></linearGradient>
    <pattern id="hex" width="28" height="48.5" patternUnits="userSpaceOnUse"><path d="M14,0 L28,8 V24 L14,32 L0,24 V8 Z M14,32 V48.5" fill="none" stroke="{S['400']}" stroke-width=".7"/></pattern>
    <linearGradient id="scan" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{S['200']}" stop-opacity="0"/><stop offset="1" stop-color="{S['200']}" stop-opacity=".55"/></linearGradient>
    <linearGradient id="ib" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{S['400']}"/><stop offset="1" stop-color="{S['700']}"/></linearGradient>
    <filter id="sh" x="-5%" y="-10%" width="110%" height="130%"><feDropShadow dx="0" dy="6" stdDeviation="7" flood-color="{S['500']}" flood-opacity=".18"/></filter>
    <clipPath id="clip"><path d="{d}"/></clipPath>
  </defs>
  <style>
    .sc {{ animation: s 5.5s linear infinite; }} @keyframes s {{ from {{ transform: translateY(-90px) }} to {{ transform: translateY({H+20}px) }} }}
    .cn {{ animation: c 2.4s ease-in-out infinite; }} @keyframes c {{ 50% {{ opacity: .35 }} }}
    .t {{ font: 800 {tsize}px {DISP}; fill: {INK}; }} .tag {{ font: 700 14px {HUD}; letter-spacing: 3px; fill: {RED}; }}
    .d {{ font: 400 15.5px {BODY}; fill: #334155; }} .chip {{ font: 600 12px {MONO}; fill: {S['800']}; text-anchor: middle; }}
    .st {{ font: 600 13px {MONO}; fill: {S['700']}; }}
    .in {{ opacity:0; animation: in .7s .2s ease-out forwards; }} @keyframes in {{ from {{ opacity:0; transform: translateY(10px) }} to {{ opacity:1; transform:none }} }}
    {css}
  </style>
  <path d="{d}" fill="url(#bg)" filter="url(#sh)"/>
  <g clip-path="url(#clip)"><rect width="{W}" height="{H}" fill="url(#hex)" opacity=".12"/><rect width="{W}" height="80" fill="url(#scan)" class="sc"/></g>
  <g class="in"><text x="28" y="50" class="tag">{esc(tag)}</text><text x="28" y="86" class="t">{esc(title)}</text>{ds}{"".join(cs)}
    <text x="{W-28}" y="213" text-anchor="end" class="st">{stats}</text></g>
  <g transform="translate({W-68} 66)"><path d="{chamfer(-36,-36,72,72,14)}" fill="url(#ib)"/>{ic}</g>
  <path d="{d}" fill="none" stroke="url(#br)" stroke-width="2.2"/>
  <path d="{corners}" fill="none" stroke="{RED}" stroke-width="2.4" class="cn"/>
</svg>'''
    return embed(svg, ["Orbitron", "Space Grotesk", "JetBrains Mono", "Rajdhani"])


def main():
    user, out, readme = sys.argv[1], sys.argv[2], sys.argv[3]
    pins = fetch_pins(user, os.environ["GITHUB_TOKEN"])
    ovs = load_overrides(os.path.join(os.path.dirname(__file__), "..", "projects.yml"))
    import hashlib
    ver = hashlib.sha1(json.dumps([pins, ovs], sort_keys=True, default=str).encode()).hexdigest()[:8]
    os.makedirs(out, exist_ok=True)
    owner = user
    links = []
    for i, r in enumerate(pins, 1):
        ov = ovs.get(r["name"].lower(), {})
        open(os.path.join(out, f"pinned-{i}.svg"), "w", encoding="utf-8").write(card(r, ov))
        owner = r["owner"]["login"]
        link = ov.get("link") or r["url"]
        links.append(f'<a href="{esc(link)}"><img src="https://raw.githubusercontent.com/{user}/{user}/output/pinned-{i}.svg?v={ver}" width="49%" alt="{esc(ov.get("title") or pretty(r["name"]))}"/></a>')
    block = "<!--PINNED:START-->\n<div align=\"center\">\n" + "\n".join(links) + "\n</div>\n<!--PINNED:END-->"
    txt = open(readme, encoding="utf-8").read()
    new = re.sub(r"<!--PINNED:START-->.*?<!--PINNED:END-->", lambda m: block, txt, flags=re.S)
    if new != txt:
        open(readme, "w", encoding="utf-8").write(new)
        print("README pinned block updated")
    print("pinned:", ", ".join(r["name"] for r in pins))


if __name__ == "__main__":
    main()
