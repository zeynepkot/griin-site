#!/usr/bin/env python3
"""Griin site builder.

Reads the JSON files in content/ (edited through the /admin panel) and writes
a static Turkish + English website into dist/. Uses only the Python standard
library, so Netlify can run it without installing anything:

    python3 build.py
"""
import html
import json
import re
import shutil
import urllib.parse
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
CONTENT = ROOT / "content"
STATIC = ROOT / "static"
DIST = ROOT / "dist"
LANGS = ("tr", "en")

ROUTES = {
    "home": {"tr": "/", "en": "/en/"},
    "about": {"tr": "/hikayemiz/", "en": "/en/our-story/"},
    "products": {"tr": "/urunler/", "en": "/en/products/"},
    "recipes": {"tr": "/tarifler/", "en": "/en/recipes/"},
    "business": {"tr": "/isletmeler-icin/", "en": "/en/for-business/"},
    "buy": {"tr": "/nereden-alinir/", "en": "/en/where-to-buy/"},
    "contact": {"tr": "/iletisim/", "en": "/en/contact/"},
    "privacy": {"tr": "/kvkk/", "en": "/en/privacy/"},
    "thanks": {"tr": "/tesekkurler/", "en": "/en/thank-you/"},
}
FONTS = ("https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400;"
         "12..96,600;12..96,800&family=Onest:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap")

PRODUCT_GROUPS = [
    ("paketli-yesillikler", "Paketli Yeşillikler", "Packaged Greens"),
    ("marullar", "Marullar", "Lettuces"),
    ("asya-yesillikleri", "Asya Yeşillikleri", "Asian Greens"),
    ("otlar", "Otlar", "Herbs"),
    ("guclu-yesillikler", "Güçlü Yeşillikler", "Power Greens"),
]


def e(value):
    return html.escape(str(value if value is not None else ""), quote=True)


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_collection(folder):
    items = []
    for path in sorted((CONTENT / folder).glob("*.json")):
        data = load(path)
        for lang in LANGS:
            data.setdefault(lang, data.get("tr", {}))
            data[lang].setdefault("url_slug", path.stem)
            data[lang]["url_slug"] = slugify(data[lang]["url_slug"]) or path.stem
        data["_id"] = path.stem
        items.append(data)
    items.sort(key=lambda d: (d["tr"].get("order") or 99, d["_id"]))
    return items


def slugify(text):
    table = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    text = str(text).translate(table).lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def num(n, lang):
    s = f"{n:g}" if isinstance(n, (int, float)) else str(n)
    return s.replace(".", ",") if lang == "tr" else s


def inline_md(text):
    text = e(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', text)


def markdown(src):
    """Small markdown subset: ## headings, - lists, > notes, paragraphs."""
    out, para, items = [], [], []

    def flush():
        if para:
            out.append("<p>" + inline_md(" ".join(para)) + "</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{inline_md(i)}</li>" for i in items) + "</ul>")
            items.clear()

    for line in (src or "").splitlines():
        s = line.strip()
        if not s:
            flush()
        elif s.startswith("## "):
            flush(); out.append(f"<h2>{inline_md(s[3:])}</h2>")
        elif s.startswith("> "):
            flush(); out.append(f"<blockquote>{inline_md(s[2:])}</blockquote>")
        elif s.startswith("- "):
            if para:
                flush()
            items.append(s[2:])
        else:
            if items:
                flush()
            para.append(s)
    flush()
    return "\n".join(out)


class Site:
    def __init__(self):
        self.settings = load(CONTENT / "settings.json")
        self.pages = {p.stem: load(p) for p in (CONTENT / "pages").glob("*.json")}
        self.products = load_collection("products")
        self.recipes = load_collection("recipes")
        self.urls = []  # (route key, {lang: path})

    # ---------- helpers ----------
    def s(self, lang):
        return self.settings.get(lang) or self.settings["tr"]

    def page(self, key, lang):
        data = self.pages.get(key, {})
        return data.get(lang) or data.get("tr", {})

    def product_url(self, p, lang):
        return ROUTES["products"][lang] + p[lang]["url_slug"] + "/"

    def recipe_anchor(self, r, lang):
        return ROUTES["recipes"][lang] + "#" + r[lang]["url_slug"]

    def abs(self, path, lang="tr"):
        return self.s(lang)["site_url"].rstrip("/") + path

    def img(self, src, alt, cls="", lazy=True, w=None, h=None):
        if not src:
            return ""
        attrs = f' class="{cls}"' if cls else ""
        if w and h:
            attrs += f' width="{w}" height="{h}"'
        if lazy:
            attrs += ' loading="lazy" decoding="async"'
        return f'<img src="{e(src)}" alt="{e(alt)}"{attrs}>'

    def whatsapp_link(self, lang, message=""):
        number = re.sub(r"\D", "", self.s(lang).get("whatsapp", ""))
        if not number:
            return ""
        q = "?text=" + urllib.parse.quote(message) if message else ""
        return f"https://wa.me/{number}{q}"

    def instagram_link(self, lang):
        handle = (self.s(lang).get("instagram") or "").lstrip("@").strip()
        return f"https://www.instagram.com/{handle}/" if handle else ""

    # ---------- layout ----------
    def logo(self, lang):
        st = self.s(lang)
        if st.get("logo"):
            return f'<img src="{e(st["logo"])}" alt="{e(st["brand"])}" height="48">'
        return f'<span class="wordmark">{e(st["brand"].lower())}</span>'

    def with_chibi_wordmark(self, text, lang):
        """Escapes text, swapping any literal 'CHIBI' for the real logo image when one is set."""
        text = text or ""
        logo = self.s(lang).get("chibi_logo")
        if not logo or "CHIBI" not in text:
            return e(text)
        img = f'<img class="chibi-wordmark" src="{e(logo)}" alt="CHIBI">'
        return img.join(e(part) for part in text.split("CHIBI"))

    def sister_berries(self):
        return "".join(
            f'<img class="berry berry-{i}" src="/img/strawberry.svg" alt="">' for i in (1, 2, 3, 4)
        )

    def layout(self, lang, key, paths, title, description, body, image=None, jsonld=None, noindex=False):
        st, ui = self.s(lang), self.s(lang)["ui"]
        other = "en" if lang == "tr" else "tr"
        path = paths[lang]
        canonical = self.abs(path, lang)
        og_src = image or st.get("og_image") or ""
        og_image = og_src if og_src.startswith("http") else (self.abs(og_src, lang) if og_src else "")
        alternates = "".join(
            f'<link rel="alternate" hreflang="{l}" href="{e(self.abs(paths[l], l))}">' for l in LANGS)
        alternates += f'<link rel="alternate" hreflang="x-default" href="{e(self.abs(paths["tr"]))}">'

        def nav_link(k, label, cls=""):
            cur = ' aria-current="page"' if k == key else ""
            c = f' class="{cls}"' if cls else ""
            return f'<a href="{ROUTES[k][lang]}"{c}{cur}>{e(label)}</a>'

        chibi_url = st.get("chibi_url")
        chibi_nav = (f'<a class="nav-chibi" href="{e(chibi_url)}" target="_blank" rel="noopener">{e(ui["nav_chibi"])} ↗</a>'
                     if chibi_url and ui.get("nav_chibi") else "")
        nav = "".join([
            nav_link("about", ui["nav_about"]),
            nav_link("products", ui["nav_products"]),
            nav_link("recipes", ui["nav_recipes"]),
            nav_link("buy", ui["nav_buy"]),
            nav_link("contact", ui["nav_contact"]),
            chibi_nav,
            nav_link("business", ui["nav_business"], "nav-cta"),
        ])
        foot_nav = "".join(
            f'<a href="{ROUTES[k][lang]}">{e(ui[n])}</a>' for k, n in [
                ("about", "nav_about"), ("products", "nav_products"), ("recipes", "nav_recipes"),
                ("business", "nav_business"), ("buy", "nav_buy"), ("contact", "nav_contact"), ("privacy", "nav_privacy")])
        cur_tr = ' aria-current="page"' if lang == "tr" else ""
        cur_en = ' aria-current="page"' if lang == "en" else ""
        foot_lang = (f'<a href="{paths["tr"]}" hreflang="tr" lang="tr"{cur_tr}>TR</a>'
                     f'<a href="{paths["en"]}" hreflang="en" lang="en"{cur_en}>EN</a>')
        contact = [f'<a href="mailto:{e(st["email"])}">{e(st["email"])}</a>'] if st.get("email") else []
        if st.get("phone"):
            contact.append(f'<a href="tel:{e(re.sub(r"[^0-9+]", "", st["phone"]))}">{e(st["phone"])}</a>')
        if self.instagram_link(lang):
            contact.append(f'<a href="{e(self.instagram_link(lang))}" rel="noopener">Instagram · @{e(st["instagram"].lstrip("@"))}</a>')
        if self.whatsapp_link(lang):
            contact.append(f'<a href="{e(self.whatsapp_link(lang))}" rel="noopener">WhatsApp</a>')
        ld = ""
        for block in (jsonld or []):
            ld += '<script type="application/ld+json">' + json.dumps(block, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
        robots = '<meta name="robots" content="noindex">' if noindex else ""
        og_locale = "tr_TR" if lang == "tr" else "en_GB"

        return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<script>(function(){{try{{var t=localStorage.getItem('griin-theme');if(t)document.documentElement.setAttribute('data-theme',t);}}catch(e){{}}}})();</script>
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
{robots}
<link rel="canonical" href="{e(canonical)}">
{alternates}
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(st['brand'])}">
<meta property="og:locale" content="{og_locale}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(canonical)}">
{f'<meta property="og:image" content="{e(og_image)}">' if og_image else ''}
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#3F6E14">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="/css/site.css">
<style>
.hero-img img[src="/img/griin-akdeniz.png"] {{height:auto;object-fit:contain;border-radius:0;background:transparent;mix-blend-mode:multiply}}
.hero-img img[src="/img/uploads/griin-akdeniz-150g.png"] {{height:auto;aspect-ratio:auto 1272/1237;object-fit:contain;border-radius:0;background:transparent;mix-blend-mode:normal;clip-path:inset(1.6% 6.8% 4.1% 6.8% round 15%)}}
.card-media img[src^="/img/griin-"] {{object-fit:contain;background:white}}
.card-media img[src^="/img/griin-paketli-"] {{aspect-ratio:1;padding:12px;box-sizing:border-box}}
#paketli-yesillikler {{scroll-margin-top:96px}}
.pd img {{height:auto}}
.kale-pair {{display:grid;gap:16px;align-self:start;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr))}}
.kale-pair figure {{margin:0;text-align:center}}
.label small {{display:block;margin-top:12px;line-height:1.5}}
</style>
{ld}</head>
<body>
<a class="skip" href="#main">{e(ui['skip'])}</a>
<header class="site">
  <div class="wrap nav">
    <a class="logo" href="{ROUTES['home'][lang]}" aria-label="{e(st['brand'])}">{self.logo(lang)}</a>
    <div class="nav-tools">
      <nav class="links" id="links" aria-label="{e(ui['menu'])}">{nav}</nav>
      <button class="theme-btn" type="button" data-theme-toggle aria-label="{e(ui['theme_toggle'])}">
        <svg class="ic-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"></circle><path d="M12 2v2M12 20v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M2 12h2M20 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4"/></svg>
        <svg class="ic-moon" viewBox="0 0 24 24" fill="currentColor"><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z"/></svg>
      </button>
      <button class="menu-btn" type="button" aria-expanded="false" aria-controls="links">{e(ui['menu'])}</button>
    </div>
  </div>
</header>
<main id="main" class="wrap">
{body}
</main>
<footer class="site">
  <div class="wrap">
    <div class="foot">
      <div style="display:grid;gap:8px;align-content:start"><span class="logo">{self.logo(lang)}</span><span>{e(st['footer_note'])}</span><div class="foot-lang">{foot_lang}</div></div>
      <nav aria-label="Footer">{foot_nav}</nav>
      <div class="contact">{''.join(contact)}</div>
    </div>
    <p class="copy">© {date.today().year} {e(st['company'])}</p>
  </div>
</footer>
<div class="cookie-banner" data-cookie-banner hidden>
  <p>{e(ui['cookie_text'])} <a href="{ROUTES['privacy'][lang]}">{e(ui['nav_privacy'])}</a></p>
  <button type="button" class="btn primary" data-cookie-accept>{e(ui['cookie_accept'])}</button>
</div>
<script src="/js/site.js" defer></script>
</body>
</html>
"""

    def write(self, path, content):
        target = DIST / path.lstrip("/")
        if path.endswith("/"):
            target = target / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def emit(self, key, paths, render, sitemap=True):
        for lang in LANGS:
            self.write(paths[lang], render(lang, paths))
        if sitemap:
            self.urls.append(paths)

    # ---------- components ----------
    def product_card(self, p, lang):
        d, ui = p[lang], self.s(lang)["ui"]
        packed = d.get("group") == "paketli-yesillikler"
        category = ("Paketli Yeşillikler" if lang == "tr" else "Packaged Greens") if packed else d.get("latin")
        size = d.get("weight", "")
        if size.endswith(" g"):
            size += " " + ui["pack"]
        chips = "".join(f'<span class="chip">{e(c)}</span>' for c in d.get("uses", []))
        slug = e(d.get("url_slug") or p.get("_id") or "")
        url = self.product_url(p, lang)
        return f"""<div class="card" data-product="{slug}">
  <a class="card-media" href="{url}">{self.img(d.get('image'), d.get('name'), w=800, h=600)}</a>
  <div class="body">
    <a class="card-link" href="{url}"><span class="latin">{e(category)}</span><h3>{e(d.get('name'))}</h3></a>
    <p class="muted">{e(d.get('short'))}</p><div class="chips">{chips}</div>
    <div class="meta"><span>{e(size)}</span><a class="details-link" href="{url}">{e(ui['details'])} →</a></div>
  </div>
</div>"""

    def soon_card(self, lang):
        pg, ui = self.page("products", lang), self.s(lang)["ui"]
        return f"""<div class="card soon"><p class="eyebrow">{e(pg.get("soon_eyebrow"))}</p>
<h3>{e(pg.get("soon_title"))}</h3><p class="muted">{e(pg.get("soon_text"))}</p>
<form class="newsletter" name="bulten" method="POST" action="{ROUTES['thanks'][lang]}" data-netlify="true" netlify-honeypot="bot-field">
  <input type="hidden" name="form-name" value="bulten"><input type="hidden" name="dil" value="{lang}">
  <p class="hp"><label>Bot <input name="bot-field" tabindex="-1" autocomplete="off"></label></p>
  <label class="sr-only" for="bulten-eposta-{lang}">{e(ui['newsletter_label'])}</label>
  <input id="bulten-eposta-{lang}" type="email" name="eposta" placeholder="{e(ui['newsletter_placeholder'])}" required>
  <button class="btn primary" type="submit">{e(ui['newsletter_cta'])}</button>
</form>
</div>"""

    def recipe_block(self, r, lang):
        d, ui = r[lang], self.s(lang)["ui"]
        ing = "".join(f"<li>{e(i)}</li>" for i in d.get("ingredients", []))
        steps = "".join(f"<li>{e(s)}</li>" for s in d.get("steps", []))
        return f"""<article class="recipe" id="{e(d['url_slug'])}">
  {self.img(d.get('image'), d.get('title'))}
  <div class="top"><span>{e(d.get('category'))}</span><span>{e(d.get('time'))} · {e(d.get('serves'))}</span></div>
  <h3>{e(d.get('title'))}</h3><p>{e(d.get('intro'))}</p>
  <ul aria-label="{e(ui['ingredients'])}">{ing}</ul>
  <details><summary>{e(ui['how_to'])}</summary><ol>{steps}</ol></details>
</article>"""

    def org_ld(self, lang):
        st = self.s(lang)
        same = [x for x in [self.instagram_link(lang), st.get("chibi_url")] if x]
        org = {"@context": "https://schema.org", "@type": "Organization", "name": st["brand"],
               "legalName": st["company"], "url": self.abs("/"), "email": st.get("email") or None,
               "sameAs": same or None,
               "logo": self.abs(st["logo"]) if st.get("logo") and not st["logo"].startswith("http") else (st.get("logo") or None)}
        return {k: v for k, v in org.items() if v}

    # ---------- pages ----------
    def render_home(self, lang, paths):
        pg, st, ui = self.page("home", lang), self.s(lang), self.s(lang)["ui"]
        promise = "".join(
            f'<div><span class="ico" aria-hidden="true">{e(i.get("icon"))}</span><h3>{e(i.get("title"))}</h3><p>{e(i.get("text"))}</p></div>'
            for i in pg.get("promise", []))
        story = "".join(f"<p>{e(p)}</p>" for p in pg.get("story_paragraphs", []))
        steps = "".join(
            f'<div class="step"><span class="n">{e(s.get("label"))}</span><h3>{e(s.get("title"))}</h3><p>{e(s.get("text"))}</p></div>'
            for s in pg.get("steps", []))
        cards = "".join(self.product_card(p, lang) for p in self.products[:6])
        recipes = "".join(self.recipe_block(r, lang) for r in self.recipes[:3])
        sister = ""
        if st.get("chibi_url"):
            sister = f"""<div class="band sister">{self.sister_berries()}
<div><p class="eyebrow">{e(pg.get('sister_eyebrow'))}</p>
<h2>{self.with_chibi_wordmark(pg.get('sister_title'), lang)}</h2><p>{self.with_chibi_wordmark(pg.get('sister_text'), lang)}</p></div>
<a class="btn" href="{e(st['chibi_url'])}" rel="noopener">{e(pg.get('sister_cta'))} ↗</a></div>"""
        body = f"""<div class="hero">
  <div>
    <h1>{e(pg.get('hero_title_before'))}<em>{e(pg.get('hero_title_highlight'))}</em>{e(pg.get('hero_title_after'))}</h1>
    <p class="lede">{e(pg.get('hero_text'))}</p>
    <div class="cta"><a class="btn primary" href="{ROUTES['products'][lang]}">{e(pg.get('hero_cta_primary'))} →</a></div>
  </div>
  <div class="hero-img">{self.img(pg.get('hero_image'), pg.get('hero_image_alt'), lazy=False, w=900, h=900)}</div>
</div>
<div class="promise">{promise}</div>
<section id="biz"><div class="story">
  <div><p class="eyebrow">{e(pg.get('story_eyebrow'))}</p><p class="big">{e(pg.get('story_big'))}</p></div>
  <div class="txt">{story}<p class="sign">— {e(pg.get('story_sign'))}</p></div>
</div></section>
<section><div class="sec-head"><p class="eyebrow">{e(pg.get('greenhouse_eyebrow'))}</p><h2>{e(pg.get('greenhouse_title'))}</h2><p>{e(pg.get('greenhouse_text'))}</p></div>
<div class="steps">{steps}</div></section>
<section><div class="sec-head"><p class="eyebrow">{e(pg.get('products_eyebrow'))}</p><h2>{e(pg.get('products_title'))}</h2><p>{e(pg.get('products_text'))}</p></div>
<div class="products">{cards}</div>
<p class="more"><a class="btn ghost" href="{ROUTES['products'][lang]}">{e(ui['all_products'])} →</a></p></section>
<section><div class="sec-head"><p class="eyebrow">{e(pg.get('recipes_eyebrow'))}</p><h2>{e(pg.get('recipes_title'))}</h2></div>
<div class="recipes">{recipes}</div>
<p class="more"><a class="btn ghost" href="{ROUTES['recipes'][lang]}">{e(ui['all_recipes'])} →</a></p></section>
<div class="band b2b"><div><p class="eyebrow">{e(ui['nav_business'])}</p><h2>{e(pg.get('business_title'))}</h2><p>{e(pg.get('business_text'))}</p></div>
<a class="btn" href="{ROUTES['business'][lang]}">{e(pg.get('business_cta'))} →</a></div>
{sister}"""
        site_ld = {"@context": "https://schema.org", "@type": "WebSite", "name": st["brand"],
                   "url": self.abs(paths[lang]), "inLanguage": lang}
        return self.layout(lang, "home", paths, pg.get("seo_title"), pg.get("seo_description") or st["default_description"],
                           body, image=None, jsonld=[self.org_ld(lang), site_ld])

    def render_about(self, lang, paths):
        pg, st, ui = self.page("about", lang), self.s(lang), self.s(lang)["ui"]
        paragraphs = "".join(f"<p>{e(p)}</p>" for p in pg.get("paragraphs", []))
        sister = ""
        if st.get("chibi_url"):
            sister = f"""<div class="band sister">{self.sister_berries()}
<div><p class="eyebrow">{e(pg.get('sister_eyebrow'))}</p>
<h2>{self.with_chibi_wordmark(pg.get('sister_title'), lang)}</h2><p>{self.with_chibi_wordmark(pg.get('sister_text'), lang)}</p></div>
<a class="btn" href="{e(st['chibi_url'])}" target="_blank" rel="noopener">{e(pg.get('sister_cta'))} ↗</a></div>"""
        body = f"""<div class="page-head"><p class="eyebrow">{e(pg.get('eyebrow'))}</p><h1>{e(pg.get('title'))}</h1><p>{e(pg.get('intro'))}</p></div>
<div class="prose">{paragraphs}<p class="sign">— {e(pg.get('sign'))}</p></div>
<div class="band b2b"><div><p class="eyebrow">{e(ui['nav_business'])}</p><h2>{e(pg.get('cta_title'))}</h2></div>
<a class="btn" href="{ROUTES['business'][lang]}">{e(ui['for_business'])} →</a></div>
{sister}"""
        return self.layout(lang, "about", paths, pg.get("seo_title"), pg.get("seo_description"), body)

    def render_products(self, lang, paths):
        pg = self.page("products", lang)
        by_group = {}
        for p in self.products:
            gid = p[lang].get("group") or p.get("tr", {}).get("group")
            by_group.setdefault(gid, []).append(p)
        pills = "".join(
            f'<a class="chip" href="#{slug}">{e(label_tr if lang != "en" else label_en)}</a>'
            for slug, label_tr, label_en in PRODUCT_GROUPS if by_group.get(slug)
        )
        sections = "".join(
            f"""<section id="{slug}"><div class="sec-head"><h2>{e(label_tr if lang != 'en' else label_en)}</h2></div>
<div class="products">{"".join(self.product_card(p, lang) for p in by_group[slug])}</div></section>"""
            for slug, label_tr, label_en in PRODUCT_GROUPS if by_group.get(slug)
        )
        body = f"""<div class="page-head"><p class="eyebrow">{e(pg.get('eyebrow'))}</p><h1>{e(pg.get('title'))}</h1><p>{e(pg.get('text'))}</p></div>
<nav class="group-nav" aria-label="{e(pg.get('title'))}">{pills}</nav>
{sections}
<div class="products">{self.soon_card(lang)}</div>"""
        return self.layout(lang, "products", paths, pg.get("seo_title"), pg.get("seo_description"), body)

    def render_product(self, p):
        def render(lang, paths):
            d, st, ui = p[lang], self.s(lang), self.s(lang)["ui"]
            packed = d.get("group") == "paketli-yesillikler"
            category = ("Paketli Yeşillikler" if lang == "tr" else "Packaged Greens") if packed else d.get("latin")
            facts_src = [(("Paket miktarı" if lang == "tr" else "Pack size"), d.get("weight")),
                         (("Saklama" if lang == "tr" else "Storage"), d.get("storage")),
                         (("Raf ömrü" if lang == "tr" else "Shelf life"), d.get("shelf_life"))]
            facts = "".join(f'<div class="fact"><span>{e(k)}</span><b>{e(v)}</b></div>' for k, v in facts_src if v)
            if d.get("usage_note"):
                facts += f'<div class="fact wide"><span>{e(ui["usage"])}</span><b>{e(d["usage_note"])}</b></div>'
            chips = "".join(f'<span class="chip">{e(c)}</span>' for c in d.get("uses", []))
            label = ""
            n = d.get("nutrition") or {}
            if d.get("show_nutrition") and n:
                rows = [("energy", f"{num(n.get('kcal'), lang)} kcal", False), ("fat", f"{num(n.get('fat'), lang)} g", False),
                        ("carb", f"{num(n.get('carb'), lang)} g", False), ("sugar", f"{num(n.get('sugar'), lang)} g", True),
                        ("fiber", f"{num(n.get('fiber'), lang)} g", False), ("protein", f"{num(n.get('protein'), lang)} g", False),
                        ("salt", f"{num(n.get('salt'), lang)} g", False)]
                source = {"kuzu-kulagi": "ANSES Ciqual", "mibuna": "MEXT", "mizuna": "MEXT", "tatsoi": "MEXT"}.get(p["_id"], "USDA FoodData Central")
                heading = "100 g için referans değerler" if lang == "tr" else "Reference values per 100 g"
                note = ("Çiğ ürün için ortalama değerlerdir. Çeşide ve yetiştirme koşullarına göre değişebilir."
                        if lang == "tr" else "Average values for raw produce. Values may vary by variety and growing conditions.")
                if source != "ANSES Ciqual":
                    note += " Karbonhidrat miktarına lif dahildir." if lang == "tr" else "Carbohydrate includes fibre."
                label = (f'<div class="label"><div class="ttl">{e(ui["nutrition_title"])}</div>'
                         f'<div class="row">{heading}</div>'
                         + "".join(f'<div class="row{" sub" if sub else ""}"><span>{e(ui[k])}</span><span>{e(v)}</span></div>'
                                   for k, v, sub in rows if k != "sugar" or n.get("sugar") is not None)
                         + f'<small>{note} · {source}</small></div>')
            photo = self.img(d.get('image'), d.get('name'), lazy=False, w=900, h=900)
            if d.get("second_image"):
                names = ("Kırmızı Kale", "Yeşil Kale") if lang == "tr" else ("Red Kale", "Green Kale")
                photo = '<div class="kale-pair">' + "".join(
                    f'<figure>{self.img(src, name, lazy=False, w=900, h=900)}<figcaption>{name}</figcaption></figure>'
                    for src, name in zip((d["image"], d["second_image"]), names)) + '</div>'
            others = "".join(self.product_card(o, lang) for o in self.products if o is not p)
            others_html = f'<section><div class="sec-head"><h2>{e(ui["all_products"])}</h2></div><div class="products">{others}</div></section>' if others else ""
            body = f"""<div class="pd">
  {photo}
  <div class="info">
    <p class="crumbs"><a href="{ROUTES['products'][lang]}">{e(ui['nav_products'])}</a> / {e(d.get('name'))}</p>
    <div style="display:grid;gap:8px"><p class="latin">{e(category)}</p><h1>{e(d.get('name'))}</h1></div>
    <p class="lede" style="margin:0;max-width:none">{e(d.get('description'))}</p>
    <div class="chips">{chips}</div>
    {('<div class="facts">' + facts + '</div>') if facts else ''}
    {label}
    <div class="cta" style="margin:0"><a class="btn primary" href="{ROUTES['buy'][lang]}">{e(ui['where_to_buy'])} →</a>
    <a class="btn ghost" href="{ROUTES['business'][lang]}">{e(ui['for_business'])}</a></div>
  </div>
</div>
{others_html}"""
            prod_ld = {"@context": "https://schema.org", "@type": "Product", "name": f"{st['brand']} {d.get('name')}",
                       "description": d.get("description"), "brand": {"@type": "Brand", "name": st["brand"]},
                       "category": "Fresh leafy greens" if lang == "en" else "Taze yeşil yapraklı sebze",
                       "url": self.abs(paths[lang])}
            if d.get("image"):
                prod_ld["image"] = self.abs(d["image"]) if not d["image"].startswith("http") else d["image"]
            crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": st["brand"], "item": self.abs(ROUTES["home"][lang])},
                {"@type": "ListItem", "position": 2, "name": ui["nav_products"], "item": self.abs(ROUTES["products"][lang])},
                {"@type": "ListItem", "position": 3, "name": d.get("name"), "item": self.abs(paths[lang])}]}
            title = f"{d.get('name')} | {st['brand']}"
            return self.layout(lang, "products", paths, title, d.get("seo_description") or d.get("short"), body,
                               image=d.get("image") if d.get("image", "").endswith((".jpg", ".jpeg", ".png", ".webp")) else None,
                               jsonld=[prod_ld, crumbs])
        return render

    def render_recipes(self, lang, paths):
        pg, st = self.page("recipes", lang), self.s(lang)
        blocks = "".join(self.recipe_block(r, lang) for r in self.recipes)
        lds = []
        for r in self.recipes:
            d = r[lang]
            ld = {"@context": "https://schema.org", "@type": "Recipe", "name": d.get("title"), "description": d.get("intro"),
                  "recipeCategory": d.get("category", "").title(), "recipeYield": d.get("serves"),
                  "totalTime": f"PT{int(d.get('time_minutes') or 0)}M" if d.get("time_minutes") else None,
                  "recipeIngredient": d.get("ingredients", []), "author": {"@type": "Organization", "name": st["brand"]},
                  "recipeInstructions": [{"@type": "HowToStep", "text": s} for s in d.get("steps", [])],
                  "url": self.abs(paths[lang]) + "#" + d["url_slug"], "inLanguage": lang}
            if d.get("image"):
                ld["image"] = self.abs(d["image"]) if not d["image"].startswith("http") else d["image"]
            lds.append({k: v for k, v in ld.items() if v})
        body = f"""<div class="page-head"><p class="eyebrow">{e(pg.get('eyebrow'))}</p><h1>{e(pg.get('title'))}</h1><p>{e(pg.get('text'))}</p></div>
<div class="recipes">{blocks}</div>"""
        return self.layout(lang, "recipes", paths, pg.get("seo_title"), pg.get("seo_description"), body, jsonld=lds)

    def consent(self, lang):
        ui = self.s(lang)["ui"]
        return (f'<label class="check"><input type="checkbox" name="kvkk_onay" value="evet" required>'
                f'<span>{e(ui["consent"])} <a href="{ROUTES["privacy"][lang]}">{e(ui["nav_privacy"])}</a></span></label>')

    def render_business(self, lang, paths):
        pg, ui = self.page("business", lang), self.s(lang)["ui"]
        lb = pg.get("labels", {})
        req = f' <small>({e(ui["required"])})</small>'
        benefits = "".join(f'<div class="step"><h3>{e(b.get("title"))}</h3><p>{e(b.get("text"))}</p></div>' for b in pg.get("benefits", []))
        segments = "".join(f"<span>{e(s)}</span>" for s in pg.get("segments", []))
        opts = lambda items: f'<option value="">{e(lb.get("select"))}</option>' + "".join(f'<option>{e(i)}</option>' for i in items)
        def choice(d):
            prefix = ("Paketli · " if lang == "tr" else "Packaged · ") if d.get("group") == "paketli-yesillikler" else ""
            return e(prefix + d["name"])
        prod_checks = "".join(
            f'<label class="check"><input type="checkbox" name="urunler" value="{choice(p[lang])}"><span>{choice(p[lang])}</span></label>'
            for p in self.products)
        body = f"""<div class="page-head"><p class="eyebrow">{e(pg.get('eyebrow'))}</p><h1>{e(pg.get('title'))}</h1><p>{e(pg.get('text'))}</p>
<div class="segments">{segments}</div></div>
<div class="steps">{benefits}</div>
<section id="teklif"><div class="form-wrap">
  <div class="sec-head" style="margin:0"><h2>{e(pg.get('form_title'))}</h2><p>{e(pg.get('form_text'))}</p></div>
  <form class="f" name="b2b-teklif" method="POST" action="{ROUTES['thanks'][lang]}" data-netlify="true" netlify-honeypot="bot-field">
    <input type="hidden" name="form-name" value="b2b-teklif"><input type="hidden" name="dil" value="{lang}">
    <p class="hp"><label>Bot <input name="bot-field" tabindex="-1" autocomplete="off"></label></p>
    <div class="grid2">
      <label>{e(lb.get('company'))}{req}<input name="isletme" required autocomplete="organization"></label>
      <label>{e(lb.get('name'))}{req}<input name="ad_soyad" required autocomplete="name"></label>
      <label>{e(lb.get('type'))}{req}<select name="isletme_turu" required>{opts(pg.get('business_types', []))}</select></label>
      <label>{e(lb.get('city'))}{req}<input name="sehir" required autocomplete="address-level2"></label>
      <label>{e(lb.get('phone'))}{req}<input name="telefon" type="tel" required autocomplete="tel"></label>
      <label>{e(lb.get('email'))}{req}<input name="eposta" type="email" required autocomplete="email"></label>
    </div>
    <label>{e(lb.get('volume'))}<select name="haftalik_hacim">{opts(pg.get('volumes', []))}</select></label>
    <fieldset><legend>{e(lb.get('products'))}</legend><div class="checks">{prod_checks}</div></fieldset>
    <label>{e(lb.get('message'))}<textarea name="mesaj"></textarea></label>
    {self.consent(lang)}
    <button class="btn primary" type="submit">{e(ui['send'])} →</button>
  </form>
</div></section>"""
        return self.layout(lang, "business", paths, pg.get("seo_title"), pg.get("seo_description"), body)

    def render_buy(self, lang, paths):
        pg, st, ui = self.page("buy", lang), self.s(lang), self.s(lang)["ui"]
        stores = pg.get("stores") or []
        if stores:
            store_html = '<ul class="stores">' + "".join(
                f'<li><b>{e(s.get("name"))}</b>{e(s.get("city"))}{" · " + e(s.get("address")) if s.get("address") else ""}'
                + (f' · <a href="{e(s["map_url"])}" rel="noopener">{"Harita" if lang == "tr" else "Map"}</a>' if s.get("map_url") else "")
                + "</li>" for s in stores) + "</ul>"
        else:
            store_html = f'<p class="muted">{e(pg.get("stores_empty"))}</p>'
        wa = self.whatsapp_link(lang, pg.get("whatsapp_message", ""))
        wa_btn = (f'<a class="btn primary" href="{e(wa)}" rel="noopener">{e(pg.get("whatsapp_cta"))} →</a>' if wa
                  else f'<a class="btn primary" href="{ROUTES["contact"][lang]}">{e(ui["nav_contact"])} →</a>')
        shop = st.get("shop_url")
        shop_btn = (f'<a class="btn ghost" href="{e(shop)}" rel="noopener">{e(pg.get("shop_cta"))} ↗</a>' if shop
                    else f'<span class="chip" style="justify-self:start">{e(pg.get("shop_soon"))}</span>')
        body = f"""<div class="page-head"><p class="eyebrow">{e(pg.get('eyebrow'))}</p><h1>{e(pg.get('title'))}</h1><p>{e(pg.get('text'))}</p></div>
<div class="buy">
  <div class="box"><h2>{e(pg.get('stores_title'))}</h2>{store_html}</div>
  <div class="box wa"><h2>{e(pg.get('whatsapp_title'))}</h2><p class="muted">{e(pg.get('whatsapp_text'))}</p>{wa_btn}</div>
  <div class="box"><h2>{e(pg.get('shop_title'))}</h2><p class="muted">{e(pg.get('shop_text'))}</p>{shop_btn}</div>
</div>
<p class="note-box">{e(pg.get('delivery_note'))}</p>
<div class="band b2b"><div><p class="eyebrow">{e(ui['nav_business'])}</p><h2>{e(self.page('home', lang).get('business_title'))}</h2></div>
<a class="btn" href="{ROUTES['business'][lang]}">{e(ui['for_business'])} →</a></div>"""
        return self.layout(lang, "buy", paths, pg.get("seo_title"), pg.get("seo_description"), body)

    def render_contact(self, lang, paths):
        pg, st, ui = self.page("contact", lang), self.s(lang), self.s(lang)["ui"]
        lb = pg.get("labels", {})
        req = f' <small>({e(ui["required"])})</small>'
        direct = f'<p><a href="mailto:{e(st["email"])}">{e(st["email"])}</a></p>' if st.get("email") else ""
        body = f"""<div class="form-wrap" style="padding-top:56px">
  <div class="sec-head" style="margin:0;min-width:0"><p class="eyebrow">{e(pg.get('eyebrow'))}</p><h1 style="font-size:clamp(36px,5.5vw,64px)">{e(pg.get('title'))}</h1><p>{e(pg.get('text'))}</p>{direct}
    <div style="margin-top:12px;display:grid;gap:12px;min-width:0">
      <iframe title="Griin Topraksız Tarım — {'Konum' if lang == 'tr' else 'Location'}"
        src="https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d3164.726193112627!2d30.723001699999998!3d37.0225602!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x14c387006e62586f%3A0x9aa88127ffa26a04!2sGriin%20Topraks%C4%B1z%20Tar%C4%B1m!5e1!3m2!1s{lang}!2str!4v1797413214297!5m2!1s{lang}!2str"
        width="100%" height="320" style="border:0;border-radius:var(--r);display:block"
        loading="lazy" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
      <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px">
        <strong>Griin Topraksız Tarım</strong>
        <a class="details-link" href="https://maps.app.goo.gl/kC5SDh2zemPMakm99" target="_blank" rel="noopener noreferrer">{'İşletme profilini aç' if lang == 'tr' else 'View business profile'} ↗</a>
      </div>
    </div>
  </div>
  <form class="f" name="iletisim" method="POST" action="{ROUTES['thanks'][lang]}" data-netlify="true" netlify-honeypot="bot-field">
    <input type="hidden" name="form-name" value="iletisim"><input type="hidden" name="dil" value="{lang}">
    <p class="hp"><label>Bot <input name="bot-field" tabindex="-1" autocomplete="off"></label></p>
    <div class="grid2">
      <label>{e(lb.get('name'))}{req}<input name="ad_soyad" required autocomplete="name"></label>
      <label>{e(lb.get('email'))}{req}<input name="eposta" type="email" required autocomplete="email"></label>
    </div>
    <label>{e(lb.get('message'))}{req}<textarea name="mesaj" required></textarea></label>
    {self.consent(lang)}
    <button class="btn primary" type="submit">{e(ui['send'])} →</button>
  </form>
</div>"""
        return self.layout(lang, "contact", paths, pg.get("seo_title"), pg.get("seo_description"), body)

    def render_privacy(self, lang, paths):
        pg = self.page("privacy", lang)
        body = f"""<div class="page-head"><h1>{e(pg.get('title'))}</h1><p class="muted">{e(pg.get('updated'))}</p></div>
<div class="prose">{markdown(pg.get('body'))}</div>"""
        return self.layout(lang, "privacy", paths, pg.get("seo_title"), pg.get("seo_description"), body)

    def render_thanks(self, lang, paths):
        pg, ui = self.page("thanks", lang), self.s(lang)["ui"]
        body = f"""<div class="page-head"><h1>{e(pg.get('title'))}</h1><p>{e(pg.get('text'))}</p>
<div class="cta"><a class="btn primary" href="{ROUTES['home'][lang]}">{e(ui['back_home'])}</a></div></div>"""
        return self.layout(lang, "thanks", paths, pg.get("seo_title"), "", body, noindex=True)

    def render_404(self):
        ui = self.s("tr")["ui"]
        ui_en = self.s("en")["ui"]
        paths = {"tr": "/404.html", "en": "/404.html"}
        body = f"""<div class="page-head"><h1>{e(ui['not_found_title'])}</h1><p>{e(ui['not_found_text'])}</p>
<p lang="en" class="muted">{e(ui_en['not_found_title'])} {e(ui_en['not_found_text'])}</p>
<div class="cta"><a class="btn primary" href="/">{e(ui['back_home'])}</a><a class="btn ghost" href="/en/">{e(ui_en['back_home'])}</a></div></div>"""
        (DIST / "404.html").write_text(self.layout("tr", "", paths, "404 | Griin", "", body, noindex=True), encoding="utf-8")

    # ---------- extras ----------
    def sitemap(self):
        today = date.today().isoformat()
        rows = []
        for paths in self.urls:
            alts = "".join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{e(self.abs(paths[l], l))}"/>' for l in LANGS)
            for lang in LANGS:
                rows.append(f"<url><loc>{e(self.abs(paths[lang], lang))}</loc><lastmod>{today}</lastmod>{alts}</url>")
        xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
               'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "\n".join(rows) + "\n</urlset>\n")
        (DIST / "sitemap.xml").write_text(xml, encoding="utf-8")
        (DIST / "robots.txt").write_text(
            f"User-agent: *\nAllow: /\nDisallow: /admin/\n\nSitemap: {self.abs('/sitemap.xml')}\n", encoding="utf-8")

    def build(self):
        if DIST.exists():
            shutil.rmtree(DIST)
        shutil.copytree(STATIC, DIST)
        self.emit("home", ROUTES["home"], self.render_home)
        self.emit("about", ROUTES["about"], self.render_about)
        self.emit("products", ROUTES["products"], self.render_products)
        for p in self.products:
            paths = {l: self.product_url(p, l) for l in LANGS}
            self.emit("product", paths, self.render_product(p))
        self.emit("recipes", ROUTES["recipes"], self.render_recipes)
        self.emit("business", ROUTES["business"], self.render_business)
        self.emit("buy", ROUTES["buy"], self.render_buy)
        self.emit("contact", ROUTES["contact"], self.render_contact)
        self.emit("privacy", ROUTES["privacy"], self.render_privacy)
        self.emit("thanks", ROUTES["thanks"], self.render_thanks, sitemap=False)
        self.render_404()
        self.sitemap()
        count = sum(1 for _ in DIST.rglob("*.html"))
        print(f"Built {count} pages into {DIST}")


if __name__ == "__main__":
    Site().build()
