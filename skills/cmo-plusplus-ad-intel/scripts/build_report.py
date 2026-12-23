#!/usr/bin/env python3
"""Turn report data into a safe HTML report. Standard library only, Python 3.8+.

  build_report.py report.json --images run/img --out run/report.html
  build_report.py report.json --images docs/img --out docs --folder --public

The default is one self-contained private file that opens in any browser.
The page contains no JavaScript. Every value is type-checked and HTML-escaped,
and the content security policy blocks scripts, forms, frames and outside images.
See assets/report-data.example.json for the data format.
"""
import argparse
import base64
import hashlib
import html
import json
import os
import re
import shutil
import sys
from urllib.parse import urlsplit

sys.dont_write_bytecode = True  # keep cache files (they record local paths) out of the skill folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_images import NAME, image_type  # noqa: E402

TYPES = {  # key: (label, colour)
    "offer": ("Offer", "#d09a2c"), "problem": ("Problem and solution", "#17704a"),
    "product": ("Product", "#e07a4f"), "lifestyle": ("Lifestyle or creator", "#4b78b8"),
    "proof": ("Proof", "#b5446e"), "thought": ("Thought leadership", "#7b61c9"),
    "corporate": ("Corporate or hiring", "#8d968f"), "none": ("No readable copy", "#d3d8d4"),
}
LIBRARIES = {  # key: (name shown, ad id pattern, link template)
    "meta": ("Meta Ad Library", r"[0-9]{5,25}", "https://www.facebook.com/ads/library/?id={0}"),
    "linkedin": ("LinkedIn Ad Library", r"[0-9]{5,25}", "https://www.linkedin.com/ad-library/detail/{0}"),
    "google": ("Google Ads Transparency Center", r"AR[0-9]{10,30}/CR[0-9]{10,30}",
               "https://adstransparency.google.com/advertiser/{0}/creative/{1}"),
}
UNSAFE = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff\ud800-\udfff]")


class Bad(ValueError):
    pass


# ---------- input checks ----------
def obj(v, where, required, optional=()):
    if not isinstance(v, dict):
        raise Bad("%s must be an object" % where)
    missing, extra = set(required) - set(v), set(v) - set(required) - set(optional)
    if missing or extra:
        raise Bad("%s: missing %s, unknown %s" % (where, sorted(missing), sorted(extra)))
    return v


def text(v, where, limit=400):
    if not isinstance(v, str):
        raise Bad("%s must be text" % where)
    v = UNSAFE.sub("", v).strip()
    if not v or len(v) > limit:
        raise Bad("%s must be 1 to %d characters" % (where, limit))
    return v


def whole(v, where, low, high):
    if type(v) is not int or not low <= v <= high:
        raise Bad("%s must be a whole number from %d to %d" % (where, low, high))
    return v


def rows(v, where, high, low=0):
    if not isinstance(v, list) or not low <= len(v) <= high:
        raise Bad("%s must be a list of %d to %d items" % (where, low, high))
    return v


def match(v, where, pattern):
    if not isinstance(v, str) or not re.fullmatch(pattern, v):
        raise Bad("%s has an invalid value" % where)
    return v


def link(v, where):
    if not isinstance(v, str) or len(v) > 500 or re.search(r"[\s\x00-\x1f\x7f\"'<>\\`]", v):
        raise Bad("%s is not a safe link" % where)
    if re.fullmatch(r"mailto:[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+(\?subject=[A-Za-z0-9%._-]*)?", v):
        return v
    try:
        u = urlsplit(v)
        ok = u.scheme == "https" and u.hostname and u.username is None
    except ValueError:
        ok = False
    if not ok:
        raise Bad("%s must be an https or mailto link" % where)
    return v


def e(v):
    return html.escape(str(v), quote=True)


# ---------- images ----------
class Images:
    def __init__(self, folder, out_folder):
        self.folder, self.out, self.seen = folder, out_folder, {}

    def src(self, name, where):
        match(name, where, NAME.pattern)
        if name in self.seen:
            return self.seen[name]
        for ext in ("jpg", "jpeg", "png", "webp"):
            path = os.path.join(self.folder or "", name + "." + ext)
            if self.folder and os.path.isfile(path) and not os.path.islink(path):
                break
        else:
            raise Bad("%s: no image file named %s" % (where, name))
        with open(path, "rb") as f:
            data = f.read()
        kind = image_type(data[:16])
        if not kind:
            raise Bad("%s: %s is not a real image" % (where, name))
        if self.out:
            target = os.path.join(self.out, "img", name + "." + kind)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if os.path.abspath(target) != os.path.abspath(path):
                shutil.copyfile(path, target)
            src = "img/%s.%s" % (name, kind)
        else:
            mime = "jpeg" if kind == "jpg" else kind
            src = "data:image/%s;base64,%s" % (mime, base64.b64encode(data).decode("ascii"))
        self.seen[name] = src
        return src


CSS = """
:root{color-scheme:light;--main:@MAIN@;--accent:@ACCENT@;--ink:#14231b;--mute:#5d6a62;--line:#e6e9e6;--serif:@SERIF@}
*{box-sizing:border-box;margin:0}html{scroll-behavior:smooth}
body{background:#fff;color:var(--ink);font:400 17px/1.6 @SANS@;-webkit-font-smoothing:antialiased;overflow-wrap:break-word}
a{color:var(--main);text-underline-offset:3px;text-decoration-thickness:1px}
:focus-visible{outline:2px solid var(--main);outline-offset:3px}
.w{max-width:1120px;margin-inline:auto;padding-inline:32px}
nav{display:flex;justify-content:space-between;align-items:baseline;padding-block:28px}
.logo{font:400 30px/1 var(--serif);letter-spacing:-.01em;color:var(--main);text-decoration:none}.logo b{font-weight:400;color:var(--accent)}
nav div{display:flex;gap:28px;font-size:15px}nav div a{text-decoration:none}nav div a:hover{text-decoration:underline}
h1,h2{font-family:var(--serif);font-weight:400;color:var(--main);letter-spacing:-.015em;text-wrap:balance}
h1{font-size:clamp(44px,6.6vw,80px);line-height:1.02;max-width:26ch}h1 em{color:var(--accent);display:block}
h2{font-size:clamp(34px,4.2vw,50px);line-height:1.08;max-width:20ch}
header{padding-top:44px;padding-bottom:48px}.lede{max-width:56ch;margin-top:26px;font-size:19px;color:var(--mute)}
.strip{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:16px}
.strip a{display:block;max-width:240px;text-decoration:none;color:var(--ink);font-size:15px}
.strip img{width:100%;aspect-ratio:9/16;object-fit:cover;border-radius:6px;display:block;margin-bottom:10px;border:1px solid var(--line)}
section{padding-top:112px}.sub{color:var(--mute);max-width:60ch;margin-top:14px}
.waf{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:32px;margin-top:44px}.waf h3{font-size:16px;font-weight:600;margin-bottom:14px}
.dots{display:grid;grid-template-columns:repeat(6,1fr);gap:5px;max-width:170px}.dots i{aspect-ratio:1;border-radius:50%;display:block}
.waf p{font-size:14.5px;color:var(--mute);margin-top:14px;line-height:1.5}
.leg{display:flex;flex-wrap:wrap;gap:8px 24px;margin-top:28px;font-size:14.5px;color:var(--mute)}.leg i{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:8px}
.f{display:grid;grid-template-columns:minmax(0,1fr) 420px;gap:72px;align-items:center;padding-block:52px;border-bottom:1px solid var(--line)}
.f:last-child{border:0;padding-bottom:0}.f h3{font:400 32px/1.15 var(--serif);color:var(--main);max-width:22ch;text-wrap:balance}.f p{margin-top:12px;color:var(--mute);max-width:54ch}
.pair{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:12px}.pair img{width:100%;height:320px;object-fit:contain;border-radius:6px;border:1px solid var(--line)}
.bars{margin-top:40px;display:grid;gap:18px;max-width:900px}.bar{display:grid;grid-template-columns:130px 1fr;align-items:center;gap:16px;font-size:16px}
.bar span{display:flex;align-items:center;gap:12px;white-space:nowrap}.bar i{height:18px;background:#17704a;border-radius:0 4px 4px 0;display:block;flex:none}.bar b{font-weight:500}
.best{display:grid;grid-template-columns:repeat(3,1fr);gap:28px;margin-top:44px}
.pick{position:absolute;opacity:0;width:1px;height:1px}
.filters{display:flex;flex-wrap:wrap;gap:6px 26px;margin:34px 0 30px}
.filters label,.more{font-weight:500;font-size:15.5px;border-bottom:2px solid transparent;color:var(--mute);padding:8px 0;cursor:pointer;display:inline-block}.filters label:hover{color:var(--main)}
.more{margin-top:40px;color:var(--main);border-color:var(--accent)}
.gal{display:grid;grid-template-columns:repeat(4,1fr);gap:44px 24px}.gal .x{display:none}
#f0:checked~#more:checked~.gal .x{display:block}#more:checked~.more{display:none}#more:focus-visible~.more{outline:2px solid var(--main);outline-offset:3px}
figure a.im{display:flex;align-items:center;justify-content:center;border:1px solid var(--line);border-radius:6px;overflow:hidden;aspect-ratio:4/5;text-decoration:none}
figure img{width:100%;height:100%;object-fit:contain;transition:transform .35s cubic-bezier(.2,.7,.2,1)}figure a.im:hover img{transform:scale(1.03)}
.nope{padding:20px;text-align:center;font-size:15px;color:var(--mute)}.nope u{color:var(--main)}
figcaption{padding-top:14px;font-size:15px;line-height:1.5}.r{display:flex;justify-content:space-between;font-weight:600}.r span{font-weight:500}
.q{font:400 21px/1.25 var(--serif);color:var(--main);margin:6px 0 8px}.s{color:var(--mute);font-size:14px}.risk{color:var(--accent);font-size:14px;font-weight:500}
.claims{margin-top:36px;border-top:1px solid var(--line)}.claims div{display:grid;grid-template-columns:130px 1.1fr 1.3fr;gap:32px;padding:20px 0;border-bottom:1px solid var(--line)}
.claims q{font:400 21px/1.3 var(--serif);color:var(--main)}.claims span{color:var(--mute);font-size:15.5px}
.gap{background:var(--main);color:#f6f2e3;margin-top:112px;padding:96px 0}.gap h2{color:#f6f2e3;font-size:clamp(38px,5.4vw,66px);max-width:17ch}.gap h2 em{color:#d9ad55}
.gap p{max-width:56ch;margin-top:24px}.btn{display:inline-block;margin:36px 24px 0 0;background:#d9ad55;color:#14231b;padding:14px 24px;text-decoration:none;font-weight:500;border-radius:4px}.btn:hover{background:#e6bd6b}.gap a.t{color:#f6f2e3;display:inline-block;margin-top:14px}
footer{padding:44px 0 64px;font-size:14.5px;color:var(--mute)}footer p{max-width:88ch;margin-top:12px}summary{cursor:pointer;color:var(--main);font-weight:500}
@media(max-width:860px){.w{padding-inline:20px}section{padding-top:76px}header{padding-top:28px;padding-bottom:40px}.strip{display:flex;overflow-x:auto;padding-bottom:8px}.strip a{flex:0 0 42%}.waf{grid-template-columns:1fr 1fr;gap:36px 24px}.f{grid-template-columns:1fr;gap:26px;padding-block:40px}.best{grid-template-columns:1fr}.gal{grid-template-columns:1fr 1fr;gap:32px 14px}.q{font-size:18px}.claims div{grid-template-columns:1fr;gap:6px}.bar{grid-template-columns:96px 1fr;gap:10px}.gap{padding:72px 0;margin-top:80px}nav div a:first-child:not(:last-child){display:none}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important}}
@media print{.filters,.more{display:none!important}.gal .x{display:block}figure,.f{break-inside:avoid}}
"""


def build(data, images, public=False):
    d = obj(data, "report", ("title", "description", "headline", "headline_accent", "lede", "branding", "brands",
                             "ads", "method", "disclaimer"),
            ("example", "mix_note", "nav", "findings", "longevity", "claims", "gap", "share_image", "credit"))
    b = obj(d["branding"], "branding", ("name",), ("suffix", "url", "main", "accent", "google_fonts"))
    main_c = match(b.get("main", "#1f3a5f"), "branding.main", r"#[0-9a-fA-F]{6}")
    accent = match(b.get("accent", "#8a4b08"), "branding.accent", r"#[0-9a-fA-F]{6}")
    gf = b.get("google_fonts", False)
    if type(gf) is not bool:
        raise Bad("branding.google_fonts must be true or false")

    brands, names, dyn = [], [], []
    for i, raw in enumerate(rows(d["brands"], "brands", 12, 1)):
        w = "brands[%d]" % i
        x = obj(raw, w, ("name", "mix"), ("cover", "longest_days"))
        name = text(x["name"], w + ".name", 60)
        if name in names:
            raise Bad("%s: %s appears twice" % (w, name))
        mix = obj(x["mix"], w + ".mix", (), TYPES)
        mix = {k: whole(mix[k], w + ".mix." + k, 0, 200) for k in TYPES if k in mix}
        whole(sum(mix.values()), w + ".mix total", 0, 200)
        days = x.get("longest_days")
        if days is not None:
            whole(days, w + ".longest_days", 0, 10000)
        names.append(name)
        brands.append((name, mix, x.get("cover"), days))

    ads = []
    for i, raw in enumerate(rows(d["ads"], "ads", 100, 1)):
        w = "ads[%d]" % i
        x = obj(raw, w, ("id", "brand", "quote", "hook", "offer", "cta", "risk"), ("image", "no_image_note", "library"))
        lib = x.get("library", "meta")
        if not isinstance(lib, str) or lib not in LIBRARIES:
            raise Bad(w + ".library must be meta, linkedin or google")
        _, pattern, template = LIBRARIES[lib]
        if x["brand"] not in names:
            raise Bad(w + ".brand is not one of the brands")
        ads.append({
            "url": template.format(*match(x["id"], w + ".id", pattern).split("/")), "lib": lib,
            "k": names.index(x["brand"]), "brand": x["brand"], "quote": text(x["quote"], w + ".quote", 300),
            "note": text(x.get("no_image_note", "Image not shown"), w + ".no_image_note", 60),
            "src": images.src(x["image"], w + ".image") if x.get("image") is not None else None,
            "image": x.get("image"),
            **{s: whole(x[s], w + "." + s, 1, 5) for s in ("hook", "offer", "cta", "risk")}})
    total = lambda a: a["hook"] + a["offer"] + a["cta"]  # noqa: E731
    out_link = 'target="_blank" rel="noopener noreferrer"'
    meta_only = all(a["lib"] == "meta" for a in ads)

    def card(a, cls=""):
        inner = ('<img loading="lazy" src="%s" alt="%s ad: %s">' % (e(a["src"]), e(a["brand"]), e(a["quote"])) if a["src"]
                 else '<span class="nope">%s<br><u>Open in the ad library</u></span>' % e(a["note"]))
        return ('<figure class="%s"><a class="im" href="%s" %s aria-label="Open this %s ad in the %s">%s</a>'
                '<figcaption><div class="r">%s<span>%d/15</span></div><p class="q">%s</p>'
                '<p class="s">Hook %d, offer %d, call to action %d</p>%s</figcaption></figure>'
                % (cls, e(a["url"]), out_link, e(a["brand"]), LIBRARIES[a["lib"]][0], inner, e(a["brand"]), total(a), e(a["quote"]),
                   a["hook"], a["offer"], a["cta"], '<p class="risk">Claim worth checking</p>' if a["risk"] > 3 else ""))

    o = []
    navs = []
    for i, n in enumerate(rows(d.get("nav", []), "nav", 4)):
        obj(n, "nav[%d]" % i, ("label", "url"))
        navs.append('<a href="%s">%s</a>' % (e(link(n["url"], "nav[%d].url" % i)), e(text(n["label"], "nav label", 40))))
    mark = e(text(b["name"], "branding.name", 40)) + ("<b>%s</b>" % e(text(b["suffix"], "branding.suffix", 20)) if b.get("suffix") else "")
    mark = '<a class="logo" href="%s">%s</a>' % (e(link(b["url"], "branding.url")), mark) if b.get("url") else '<span class="logo">%s</span>' % mark
    o.append('<nav class="w">%s<div><a href="#ads">See the ads</a>%s</div></nav><main>' % (mark, "".join(navs)))
    o.append('<header class="w"><h1>%s <em>%s</em></h1><p class="lede">%s</p></header>'
             % (e(text(d["headline"], "headline", 120)), e(text(d["headline_accent"], "headline_accent", 80)), e(text(d["lede"], "lede", 600))))
    covers = []
    for name, _, cover, _ in brands:
        if cover is not None:
            a = next((a for a in ads if a["image"] == cover and a["brand"] == name), None)
            if not a:
                raise Bad("cover %r is not an image of an ad by %s" % (cover, name))
            covers.append('<a href="%s" %s><img src="%s" alt="%s ad">%s</a>' % (e(a["url"]), out_link, e(a["src"]), e(name), e(name)))
    if covers:
        o.append('<div class="w strip">%s</div>' % "".join(covers))

    used = [k for k in TYPES if any(m.get(k) for _, m, _, _ in brands)]
    if used:
        o.append('<section class="w"><h2>What each brand leads with</h2><p class="sub">%s</p><div class="waf">'
                 % e(text(d.get("mix_note", "Each dot is one ad from the sample."), "mix_note", 200)))
        for name, mix, _, _ in brands:
            shown = [(k, n) for k, n in mix.items() if n]
            o.append('<div><h3>%s</h3><div class="dots" aria-hidden="true">%s</div><p>%s</p></div>' % (
                e(name), "".join('<i class="c-%s"></i>' % k * n for k, n in shown),
                "<br>".join("%s %d" % (TYPES[k][0], n) for k, n in shown) or "No ads found"))
        o.append('</div><div class="leg">%s</div></section>' % "".join('<span><i class="c-%s"></i>%s</span>' % (k, TYPES[k][0]) for k in used))

    found = rows(d.get("findings", []), "findings", 8)
    if found:
        o.append('<section class="w"><h2>What stands out</h2><div>')
        for i, f in enumerate(found):
            w = "findings[%d]" % i
            obj(f, w, ("title", "text"), ("images",))
            pics = "".join('<img src="%s" alt="%s">' % (e(images.src(p["name"], w)), e(text(p["alt"], w + " alt", 200)))
                           for p in (obj(p, w + ".images", ("name", "alt")) for p in rows(f.get("images", []), w + ".images", 2)))
            o.append('<div class="f"><div><h3>%s</h3><p>%s</p></div>%s</div>' % (
                e(text(f["title"], w + ".title", 90)), e(text(f["text"], w + ".text", 600)), '<div class="pair">%s</div>' % pics if pics else ""))
        o.append("</div></section>")

    runs = sorted((x for x in brands if x[3] is not None), key=lambda x: -x[3])
    if runs:
        lo = obj(d.get("longevity", {"title": "How long ads keep running", "text": "Days served by each brand's longest-running Google ad in the sample."}), "longevity", ("title", "text"))
        top = max(runs[0][3], 1)
        o.append('<section class="w"><h2>%s</h2><p class="sub">%s</p><div class="bars">' % (e(text(lo["title"], "longevity.title", 90)), e(text(lo["text"], "longevity.text"))))
        for i, (name, _, _, days) in enumerate(runs):
            dyn.append(".l%d{width:calc((100%% - 90px)*%.4f)}" % (i, days / top))
            o.append('<div class="bar"><b>%s</b><span><i class="l%d"></i>%d days</span></div>' % (e(name), i, days))
        o.append("</div></section>")

    best = sorted(ads, key=lambda a: (-total(a), a["risk"]))[:3]
    o.append('<section class="w"><h2>The strongest ads</h2><p class="sub">Scored out of 15 on hook, offer and call to action.</p><div class="best">%s</div></section>' % "".join(card(a) for a in best))

    groups = [[a for a in ads if a["k"] == k] for k in range(len(names))]
    order = [g[i] for i in range(max(map(len, groups))) for g in groups if i < len(g)]
    o.append('<section class="w" id="ads"><h2>Browse the ads</h2><p class="sub">%d distinct messages, scored. Select any ad to open it in %s.</p>'
             % (len(ads), "Meta\'s Ad Library" if meta_only else "its ad library"))
    labels = ["All"] + names
    o.append("".join('<input class="pick" type="radio" name="brand" id="f%d"%s>' % (i, " checked" if not i else "") for i in range(len(labels))))
    o.append('<input class="pick" type="checkbox" id="more">')
    o.append('<div class="filters">%s</div>' % "".join('<label for="f%d">%s</label>' % (i, e(n)) for i, n in enumerate(labels)))
    o.append('<div class="gal">%s</div>' % "".join(card(a, "b%d%s" % (a["k"] + 1, " x" if i > 7 else "")) for i, a in enumerate(order)))
    if len(ads) > 8:
        o.append('<label class="more" for="more">Show all %d</label>' % len(ads))
    o.append("</section>")
    for i in range(len(labels)):
        dyn.append('#f%d:checked~.filters label[for="f%d"]{color:var(--main);border-color:var(--accent)}' % (i, i))
        dyn.append('#f%d:focus-visible~.filters label[for="f%d"]{outline:2px solid var(--main);outline-offset:3px}' % (i, i))
        if i:
            dyn.append("#f%d:checked~.gal figure,#f%d:checked~.more{display:none}#f%d:checked~.gal .b%d{display:block}" % (i, i, i, i))

    claims = rows(d.get("claims", []), "claims", 20)
    if claims:
        o.append('<section class="w"><h2>Claims worth checking</h2><p class="sub">Specific claims are the ones a regulator or a careful buyer may ask a brand to support. These are observations, not legal advice.</p><div class="claims">')
        for i, c in enumerate(claims):
            w = "claims[%d]" % i
            obj(c, w, ("brand", "quote", "note"))
            if c["brand"] not in names:
                raise Bad(w + ".brand is not one of the brands")
            o.append("<div><b>%s</b><q>%s</q><span>%s</span></div>" % (e(c["brand"]), e(text(c["quote"], w + ".quote", 300)), e(text(c["note"], w + ".note"))))
        o.append("</div></section>")
    o.append("</main>")
    if d.get("gap") is not None:
        g = obj(d["gap"], "gap", ("lead", "accent", "text"), ("links",))
        ls = []
        for i, n in enumerate(rows(g.get("links", []), "gap.links", 2)):
            obj(n, "gap.links", ("label", "url"))
            ls.append('<a class="%s" href="%s">%s</a>' % ("t" if i else "btn", e(link(n["url"], "gap link")), e(text(n["label"], "gap label", 40))))
        o.append('<div class="gap"><div class="w"><h2>%s <em>%s</em></h2><p>%s</p>%s</div></div>' % (
            e(text(g["lead"], "gap.lead", 90)), e(text(g["accent"], "gap.accent", 60)), e(text(g["text"], "gap.text", 600)), "".join(ls)))
    credit = "<p>%s</p>" % e(text(d["credit"], "credit", 200)) if d.get("credit") else ""
    o.append('<footer><div class="w"><details><summary>How this was done</summary><p>%s</p></details>%s<p>%s</p></div></footer>'
             % (e(text(d["method"], "method", 2000)), credit, e(text(d["disclaimer"], "disclaimer", 600))))

    serif, sans = '"Iowan Old Style",Georgia,serif', "system-ui,-apple-system,\"Segoe UI\",Roboto,sans-serif"
    if gf:
        serif, sans = '"Instrument Serif","Times New Roman",serif', "Inter,system-ui,sans-serif"
    css = CSS.replace("@MAIN@", main_c).replace("@ACCENT@", accent).replace("@SERIF@", serif).replace("@SANS@", sans)
    css += "".join(".c-%s{background:%s}" % (k, TYPES[k][1]) for k in used) + "".join(dyn) + "\n"
    digest = base64.b64encode(hashlib.sha256(css.encode("utf-8")).digest()).decode("ascii")
    policy = ("default-src 'none'; script-src 'none'; img-src %s; style-src 'sha256-%s'%s; font-src %s; base-uri 'none'; form-action 'none'"
              % ("'self'" if images.out else "data:", digest, " https://fonts.googleapis.com" if gf else "",
                 "https://fonts.gstatic.com" if gf else "'none'"))
    title, desc = e(text(d["title"], "title", 120)), e(text(d["description"], "description", 300))
    share = ""
    if public and d.get("share_image"):
        share = ('<meta property="og:title" content="%s"><meta property="og:description" content="%s">'
                 '<meta property="og:image" content="%s"><meta name="twitter:card" content="summary_large_image">\n'
                 % (title, desc, e(link(d["share_image"], "share_image"))))
    return ('<!DOCTYPE html>\n<html lang="en-GB">\n<head>\n<meta charset="utf-8">\n'
            '<meta http-equiv="Content-Security-Policy" content="%s">\n<meta name="referrer" content="no-referrer">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n%s<title>%s</title>\n<meta name="description" content="%s">\n%s%s'
            '<style>%s</style>\n</head>\n<body>\n%s\n</body>\n</html>\n' % (
                e(policy), "" if public else '<meta name="robots" content="noindex, nofollow, noarchive">\n', title, desc, share,
                '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&amp;family=Inter:wght@400;500;600&amp;display=swap">\n' if gf else "",
                css, "\n".join(o)))


def main(argv=None):
    p = argparse.ArgumentParser(description="Build a safe HTML report")
    p.add_argument("data")
    p.add_argument("--images", help="folder with the ad images")
    p.add_argument("--out", required=True, help="an .html file, or a folder with --folder")
    p.add_argument("--folder", action="store_true", help="write index.html plus img/ instead of one file")
    p.add_argument("--public", action="store_true", help="only when the user asked for a public page")
    p.add_argument("--allow-example", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--force", action="store_true", help="replace an existing report")
    o = p.parse_args(argv)
    target = os.path.join(o.out, "index.html") if o.folder else o.out
    try:
        if not o.folder and not o.out.lower().endswith(".html"):
            raise Bad("--out must end in .html, or add --folder")
        if os.path.exists(target) and not o.force:
            raise Bad("%s already exists. Add --force to replace it." % target)
        with open(o.data, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and data.get("example") and not o.allow_example:
            raise Bad("this is still the example data. Replace every value and remove the example line.")
        page = build(data, Images(o.images, o.out if o.folder else None), o.public)
    except (Bad, OSError, ValueError) as err:
        print("STOP: %s" % err, file=sys.stderr)
        return 2
    os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
    with open(target, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print("%s report written to %s" % ("PUBLIC" if o.public else "Private", os.path.abspath(target)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
