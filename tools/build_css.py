"""Makes static/css/tailwind.site.css and tailwind.main.css from the class names in the project.

Run it after using a Tailwind class name that was not used before:  python tools/build_css.py
Needs Playwright (pip install playwright) and Chrome. It runs Tailwind's own browser build once,
here, so visitors do not have to run it on every page.
"""
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS = ('accounts', 'chat', 'core', 'courses', 'dashboard')
TAILWIND = 'https://cdn.tailwindcss.com/3.4.17'


def sources(name):
    """The files whose class names go into this stylesheet."""
    if name == 'main':
        return sorted([*(ROOT / 'manager').rglob('*.html'), *(ROOT / 'manager').glob('*.py')])
    files = [ROOT / 'templates', *(ROOT / app / 'templates' for app in APPS)]
    return sorted([p for folder in files for p in folder.rglob('*.html')]
                  + [p for app in APPS for p in (ROOT / app).glob('*.py')]
                  + list((ROOT / 'static/js').glob('*.js')))


def class_names(name):
    """Names written in class="..." or handed to classList/className, without template tags."""
    found = set()
    for path in sources(name):
        text = re.sub(r'\{%.*?%\}|\{\{.*?\}\}', ' ', path.read_text(encoding='utf8'), flags=re.S)
        for part in re.findall(r'class(?:Name)?\s*=\s*"([^"]*)"|class(?:Name)?\s*=\s*\'([^\']*)\'|classList\.\w+\(([^)]*)\)', text):
            found.update(re.split(r'[\s"\'`,]+', ' '.join(part)))
    return {c for c in found if re.fullmatch(r'-?[a-z][\w:/.\[\]%#(),!-]*', c)}


def build():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='chrome')
        for name in ('site', 'main'):
            words = set()
            for path in sources(name):
                text = path.read_text(encoding='utf8')
                words.update(re.split(r'[\s"\'`<>={}]+', text))
                words.update(re.split(r'[\s"<>{}]+', text))   # names such as content-['']
            config = (ROOT / f'tools/tailwind.{name}.js').read_text(encoding='utf8')
            page = browser.new_page()
            page.set_content(f'<html><head><script src="{TAILWIND}"></script><script>{config}</script></head>'
                             f'<body><div class="{html.escape(" ".join(sorted(words)))}"></div></body></html>')
            page.wait_for_function("[...document.querySelectorAll('style')].some(s => s.textContent.includes('--tw-'))")
            page.wait_for_timeout(1500)
            css = page.evaluate("[...document.querySelectorAll('style')].find(s => s.textContent.includes('--tw-')).textContent")
            (ROOT / f'static/css/tailwind.{name}.css').write_text(css.strip() + '\n', encoding='utf8', newline='\n')
            (ROOT / f'tools/tailwind.{name}.txt').write_text('\n'.join(sorted(class_names(name))) + '\n', encoding='utf8', newline='\n')
            print(name, len(css) // 1024, 'KB')
        browser.close()


if __name__ == '__main__':
    build()
