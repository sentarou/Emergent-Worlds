"""Compile the public, read-only site. Never copy a data directory or owner files."""
from html import escape
import json
from pathlib import Path
import shutil
import sys

if __package__:
    from . import metadata as seo, residents
else:
    import metadata as seo
    import residents

PUBLIC = Path(__file__).resolve().parent
ROOT = PUBLIC.parent
SITE = PUBLIC / 'site'
LIVE_TITLE = 'Live AI Civilization Simulation | Emergent Worlds'
GUIDES = {
    '/how-it-works/': (
        'How the AI civilization simulation works',
        'How does one Qwen3 model play 100 different people? Follow a dinner invitation through two residents’ memories and see how the simulation resolves their choices.',
        'live', 1400, 977, 'Sixteen responses arriving together in the live decision log.',
        '/live/#live', 'Watch the model reply'),
    '/technology/': (
        'From watermills to spaceflight',
        'Explore the 18 technologies in Emergent Worlds. See how residents test inventions, cope with pollution and decide whether to build a spacecraft.',
        'technology', 1400, 1063, 'Alderfall’s research and prototypes in the Medieval era.',
        '/live/#progress', 'See current discoveries'),
    '/stories/watermills/': (
        'How Otto Ha helped Alderfall finish its first watermill',
        'Two residents went to cut timber. One came back with four wood, the other with six. The decisions on turn 37 reveal what changed between their trips.',
        'decision', 1220, 1182, 'Otto Ha’s decision on turn 37, including its cost and consequences.',
        '/live/#turn/5/37', 'Read Otto’s full decision'),
}
RELATED = (('Live view', '/live/'), ('Resident archive', '/residents/'),
           ('How it works', '/how-it-works/'), ('Technology', '/technology/'),
           ('The first watermill', '/stories/watermills/'))


def links(route):
    return ''.join(f'<a href="{path}">{label}</a>' for label, path in RELATED if path != route)


def article(route, guide):
    heading, description, image, width, height, caption, action, label = guide
    copy = (SITE / 'articles' / (route.split('/')[-2] + '.html')).read_text()
    src = f'/images/{image}.png'
    body = f"""<article>
    <div class="kicker">Alderfall · <time datetime="{seo.PUBLISHED}">December 29, 2026</time></div>
    <h1>{heading}</h1>
    <p class="deck">{description}</p>
    <div class="chapters">
      <div>{copy}</div>
      <figure>
        <a href="{src}"><img src="{src}" width="{width}" height="{height}" alt="{caption}"></a>
        <figcaption>{caption} <a href="{action}">{label} →</a></figcaption>
      </figure>
    </div>
    </article>"""
    return body, src


def build_archive(write, nav, footer):
    def publish(route, title, description, body, path, **extra):
        crumbs = [(seo.NAME, '/'), *path]
        trail = ''.join(f'<li><a href="{url}">{escape(label)}</a></li>' for label, url in crumbs[:-1])
        trail += f'<li aria-current="page">{escape(crumbs[-1][0])}</li>'
        head = seo.head(route, title, description, crumbs=crumbs, **extra)
        styles = '<link rel="stylesheet" href="/residents.css">' if route.startswith('/residents/') else ''
        write(route, f"""<!doctype html>
<html lang="en"><head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#0b0f15">
  {head}
  <link rel="icon" href="/live/mark.svg">
  <link rel="stylesheet" href="/navigation.css">
  <link rel="stylesheet" href="/site.css">
  <link rel="stylesheet" href="/reading.css">{styles}
</head><body>
{nav}
<main class="reading">
  <nav class="trail" aria-label="Breadcrumb"><ol>{trail}</ol></nav>
  {body}
  <nav class="related" aria-label="More from Emergent Worlds">{links(route)}</nav>
</main>
{footer}
</body></html>
""")

    for route, guide in GUIDES.items():
        heading, description = guide[:2]
        body, src = article(route, guide)
        title = heading + ' | Emergent Worlds'
        if route == '/technology/':
            title = 'AI Civilization Technology from Watermills to Spaceflight'
        elif route == '/stories/watermills/':
            title = 'Alderfall’s First Watermill · Turn 37 | Emergent Worlds'
        publish(route, title, description, body, [(heading, route)], article_image=src)

    data = json.loads((PUBLIC / 'founding.json').read_text())
    if data['tick'] != 84 or sorted(p['id'] for p in data['people']) != list(range(1, 101)):
        raise ValueError('Expected the first three seasons of Alderfall, with 100 residents')
    directory = [('Residents', '/residents/')]
    ordered = sorted(data['people'], key=lambda p: (p['role'], p['name'].casefold()))
    items = [(p['name'], f'/residents/{p["id"]}/') for p in ordered]
    publish('/residents/', 'Meet Alderfall’s 100 AI Residents | Emergent Worlds',
            'Explore the first 8,400 choices in Alderfall. Browse 100 AI residents by trade and follow each person’s beliefs, decisions, relationships and live history.',
            """<div class="kicker">First three seasons · Turn 84</div>
            <h1>Alderfall’s 100 AI residents</h1>
            <p class="deck">One language model, 100 separate histories. Explore the first 8,400 decisions by trade, then follow a resident into the <a href="/live/#people">live world</a> to see what happened next.</p>"""
            + residents.directory(data), directory, kind='CollectionPage', items=items)
    for p in data['people']:
        pid = int(p['id'])
        name, role = escape(p['name']), escape(p['role'])
        route = f'/residents/{pid}/'
        body = f"""<div class="identity">
          <img width="96" height="96" src="/images/people/{pid}.png" alt="">
          <div><div class="kicker">{role} · Alderfall</div><h1>{name}</h1>
          <p>First three seasons · Turn 84</p></div>
          <a class="primary" href="/live/#resident/{pid}">Follow live history →</a>
        </div>"""
        publish(route, f'{p["name"]}, {p["role"]} in Alderfall | Emergent Worlds',
                residents.description(data, pid), body + residents.profile(data, pid),
                directory + [(p['name'], route)])


def build_live(target, write, nav):
    page = (ROOT / 'web/index.html').read_text()
    page = page.replace('src="/', 'src="/live/').replace('href="/', 'href="/live/')
    head = seo.head('/live/', LIVE_TITLE,
                    'Watch Alderfall’s AI residents live. Inspect the map, read model replies as they arrive and trace every choice to its costs, memories and consequences.',
                    crumbs=[(seo.NAME, '/'), ('Live view', '/live/')])
    page = page.replace('<title>Alderfall · Observador del mundo</title>', head)
    page = page.replace('</head>', '<link rel="stylesheet" href="/navigation.css"></head>')
    page = page.replace('<body>', '<body>' + nav)
    page = page.replace('Conectando con Alderfall…', """<div class="card pad">
      <h1>Live AI civilization simulation</h1>
      <p>Follow the residents of Alderfall as they trade, build and choose what to discover next.
      Select a resident to see the memories, Qwen3 replies and outcomes behind each choice.</p>
      <noscript>Enable JavaScript for live updates or browse the <a href="/residents/">first three seasons</a>.</noscript>
      </div>""")
    page = page.replace('<footer class="shell"></footer>', f"""<footer class="shell">
      <a href="{seo.PROJECT}">Emergent Worlds by Blaine Bouvier</a></footer>
      <div class="shell more-reading" role="navigation" aria-label="More from Emergent Worlds">
      <span><a href="/">Emergent Worlds</a> / Live view</span>{links('/live/')}</div>""")
    write('/live/', page)
    for name in ('mark.svg', 'app.js', 'map.js', 'portraits.js', 'atlas.js', 'icons.js', 'style.css'):
        text = (ROOT / 'web' / name).read_text()
        if name == 'app.js':
            text = text.replace("'/api/", "'/live/api/").replace('"/mark.svg"', '"/live/mark.svg"')
            text = text.replace("document.title=home()", f"document.title=route()[0]==='world'?'{LIVE_TITLE}':home()")
        if name == 'style.css':
            text += '\n.more-reading{display:flex;flex-wrap:wrap;gap:12px 24px;padding-block:12px 30px;color:#51e2bc;font-size:14px}\n'
        (target / 'live' / name).write_text(text)


def build(target):
    target.mkdir(parents=True, exist_ok=False)
    routes = set()

    def write(route, html):
        if route in routes:
            raise ValueError(route)
        routes.add(route)
        folder = target / route.lstrip('/')
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'index.html').write_text(html)

    nav = (SITE / 'navigation.html').read_text()
    homepage = (SITE / 'index.html').read_text().replace('<!-- KAIRO_NAV -->', nav)
    head = seo.head('/', 'AI Civilization Simulation with 100 Agents | Emergent Worlds',
                    'Watch 100 AI founders build a civilization in real time. Explore their memories, relationships, inventions and every decision in the live town of Alderfall.')
    write('/', homepage.replace('<!-- SEO_HEAD -->', head))
    footer = homepage[homepage.index('<footer>'):homepage.index('</footer>') + len('</footer>')]
    build_live(target, write, nav)
    build_archive(write, nav, footer)
    seo.discovery(target, routes)
    for name in ('navigation.css', 'site.css', 'site.js', 'settlement.js', 'residents.css', 'reading.css'):
        shutil.copyfile(SITE / name, target / name)
    images = target / 'images'
    (images / 'people').mkdir(parents=True)
    for name in ('world.png', 'resident.png', 'live.png', 'technology.png', 'decision.png'):
        shutil.copyfile(ROOT / 'docs/screenshots' / name, images / name)
    for name in ('settlement.webp', 'otto.png', 'emergent-worlds.jpg'):
        shutil.copyfile(PUBLIC / 'images' / name, images / name)
    for pid in range(1, 101):
        name = f'people/{pid}.png'
        shutil.copyfile(PUBLIC / 'images' / name, images / name)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
