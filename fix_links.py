#!/usr/bin/env python3
"""Run in anc5c07-site. Preview by default; --apply edits; --check audits built HTML.
Python 3.9+. No third-party modules. Does not commit, push, or edit _config.yml.
"""
import argparse, collections, difflib, html, os, re, sys, tempfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import urlopen

p = argparse.ArgumentParser(description=__doc__)
mode = p.add_mutually_exclusive_group()
mode.add_argument('--apply', action='store_true', help='write reviewed source changes')
mode.add_argument('--check', type=Path, metavar='DIR', help='audit a Jekyll output directory')
p.add_argument('--baseurl', default='/anc5c07-site', help="use --baseurl '' for official build")
p.add_argument('--diff', action='store_true', help='show unified source diff')
p.add_argument('--hero', type=Path, help='offline copy of theme _includes/page__hero.html')
args = p.parse_args()
base = args.baseurl.rstrip('/')
if base and not re.fullmatch(r'/[a-zA-Z0-9._-]+', base):
    p.error('expected a single subpath, e.g. /anc5c07-site')
def read(f):
    return f.read_bytes().decode('utf-8')

def audit(folder):
    folder = folder.resolve()
    files = sorted(folder.rglob('*.html'))
    if not files or not (folder/'index.html').is_file():
        p.error('expected generated site directory containing index.html')
    stats = collections.Counter()
    paths = set()
    class Audit(HTMLParser):
        def handle_starttag(self, tag, attrs):
            for attr, raw in attrs:
                if not raw or attr not in ('href','src','poster','action','srcset','style'):
                    continue
                if tag == 'link' and dict(attrs).get('rel') not in ('stylesheet','icon','preload'):
                    continue
                if attr == 'style':
                    links = re.findall(r"""url\(\s*['"]?([^'")]+)""",raw)
                elif attr == 'srcset':
                    links = [part.split()[0] for part in raw.split(',') if part.strip()] if 'data:' not in raw else []
                else:
                    links = [raw.strip()]
                for link in links:
                    if not link or link.startswith(('#','?','//')): continue
                    u = urlsplit(link)
                    if u.scheme or u.netloc:
                        if not (base and u.hostname == 'vjkapur.com'): continue
                    path = unquote(urlsplit(urljoin(page,link)).path)
                    if link in ('URL','TODO'):
                        kind = 'placeholder'
                    elif base and not (path == base or path.startswith(base+'/')):
                        kind = 'missing prefix'
                        paths.add(path)
                    elif base and (path+'/').startswith(base+base+'/'):
                        kind = 'double prefix'
                    else:
                        dest = (folder/path[len(base):].lstrip('/')).resolve()
                        if folder not in dest.parents and dest!=folder: continue
                        if dest.is_file() or (dest/'index.html').is_file() or Path(str(dest)+'.html').is_file(): continue
                        kind = 'missing target'
                    stats[kind] += 1
                    print(f'{kind}: {rel}:{self.getpos()[0]} {tag}.{attr} {link}')
    for f in files:
        rel = f.relative_to(folder).as_posix()
        page = base+'/'+rel
        parser = Audit()
        parser.feed(read(f))
        parser.close()
    print(f'{len(files)} HTML files; {stats["missing prefix"]} missing prefixes ({len(paths)} paths); '
          f'{stats["double prefix"]} double prefixes; {stats["missing target"]} missing targets; {stats["placeholder"]} placeholders')
    return int(bool(sum(stats.values())))

if args.check:
    sys.exit(audit(args.check))

if not (Path('_config.yml').is_file() and Path('_pages').is_dir() and Path('index.md').is_file()):
    p.error('run from the anc5c07-site repository root')
edits = {}
reviews = []
totals = collections.Counter()
hero = Path('_includes/page__hero.html')
# Skip examples, comments, and expressions already processed by Liquid.
protected = re.compile(r"""(?ms)
    ^[ ]{0,3}(?P<fence>`{3,}|~{3,})[^\n]*\n.*?^[ ]{0,3}(?P=fence)[\t ]*\r?$
    | <!--.*?--> | <(?P<code>pre|code|script|style)\b[^>]*>.*?</(?P=code)\s*>
    | {%[-]?\s*(?P<block>raw|comment)\s*[-]?%}.*?{%[-]?\s*end(?P=block)\s*[-]?%}
    | {{.*?}} | {%.*?%} | (?P<ticks>`+)[^\n]*?(?P=ticks)
""",re.X|re.I)
# Match only destination tokens; keep link labels, titles and fragments intact.
dest = re.compile(r"""(?mx)
    (?P<html>\b(?:href|src|poster)\s*=\s*(?P<q>["']))(?P<h>[^"'\n<>]+)(?P=q)
    | (?P<md>\]\([ \t]*|^[ \t]{0,3}\[[^\]\n]+\]:[ \t]*)
      (?P<m>\(/issues/[^()\s]*\)|(?:[^\s()<>]|\([^\s()]*\))+)
    | (?P<angle>\]\(\s*<)(?P<a>/[^<>\n]+)>
""",re.I)
def rewrite(text, counts):
    def change(m):
        key = 'h' if m['h'] else 'm' if m['m'] else 'a'
        val = m[key]
        path = val
        if path.startswith('(/issues/') and path.endswith(')'): path = path[1:-1]
        if path.startswith('issues/'): path = '/'+path
        if not path.startswith('/') or path.startswith('//') or any(c in path for c in "{}\n\r"):
            return m[0]
        if base and (path==base or path.startswith(base+'/')): path = path[len(base):] or '/'
        quote = '"' if m['q']=="'" else "'"
        if quote in path: return m[0]
        liquid = '{{ '+quote+path+quote+' | relative_url }}'
        counts['html' if key=='h' else 'markdown'] += 1
        return m[0][:m.start(key)-m.start()]+liquid+m[0][m.end(key)-m.start():]
    parts = []
    start = 0
    for m in protected.finditer(text):
        parts.extend([dest.sub(change,text[start:m.start()]),m[0]])
        start=m.end()
    parts.append(dest.sub(change,text[start:]))
    # A loop can emit many links from a single prefix plus a Liquid variable.
    # Keep the variable outside of the new Liquid expression.
    result=''.join(parts)
    dynamic=re.compile(r"""(?i)(?:\b(?:src|href|poster)\s*=\s*["']|\]\()(?P<path>/(?!/)[\w./-]*)(?={{)""")
    def prefix(m):
        path=m['path']
        if base and path.startswith(base+'/'): return m[0]
        counts['dynamic']+=1
        return m[0][:-len(path)]+'{{ site.baseurl }}'+path
    def segment(s):
        return dynamic.sub(prefix,s)
    # Re-scan with protected code and comments still excluded.
    bits=[]
    pos=0
    for token in protected.finditer(result):
        if token[0].startswith('{{'):
            bits.append(segment(result[pos:token.start()]+'{{')[:-2])
        else:
            bits.append(result[pos:token.start()])
        bits.append(token[0])
        pos=token.end()
    bits.append(result[pos:])
    return ''.join(bits)

def plan(f,old,new,c):
    if new==old: return
    if f.is_symlink() or Path.cwd() not in f.resolve().parents: p.error(f'unsafe path: {f}')
    edits[f]=(old,new)
    totals.update(c)
    print(f'{f}: {dict(c)}')
    if args.diff:
        print(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),str(f),str(f))),end='')

sources=set(Path('.').glob('*.md'))|set(Path('.').glob('*.html'))
for folder in ('_pages','_posts','_includes','_layouts'):
    sources.update(f for f in Path(folder).rglob('*') if f.suffix.lower() in ('.md','.markdown','.html','.htm','.liquid'))
captions=0
for f in sorted(sources):
    if f == hero or f.name.lower().startswith('readme.') or f.is_symlink(): continue
    old=read(f)
    fm=re.match(r'\A\ufeff?---[ \t]*\r?\n.*?^---[ \t]*\r?(?:\n|$)',old,re.S|re.M)
    if not fm and f.parts[0] not in ('_includes','_layouts'): continue
    header=old[:fm.end()] if fm else ''
    text=old[len(header):]
    captions+=len(re.findall(r'(?m)^\s*caption:.*?(?:\]\(|href=["\x27])/assets/',header))
    c=collections.Counter()
    new=header+rewrite(text,c)
    plan(f,old,new,c)
    for i,line in enumerate(old.splitlines(),1):
        if re.search(r'\]\((?:URL|TODO)\)|\b(?:src|href)=["\x27](?:URL|TODO)["\x27]',line):
            reviews.append(f'{f}:{i}: placeholder link(s)')
        if re.search(r'\]\(the-benefits-of-a-247-parking-lane\)',line):
            reviews.append(f'{f}:{i}: check whether this needs a leading #')

# Theme caption strings are Markdown inside YAML. Apply the base path at render
# time in the theme's existing caption expression, not inside YAML values.
if captions:
    before=read(hero) if hero.exists() else ''
    theme=before
    print(f'{captions} asset caption lines in front matter')
    if not theme:
        if args.hero:
            theme=read(args.hero)
        else:
            match=re.search(r"""(?m)^remote_theme\s*:\s*['"]?mmistakes/minimal-mistakes@(v?\d+\.\d+\.\d+)\b""",read(Path('_config.yml')))
            if not match: p.error('provide the theme page__hero.html with --hero PATH (no pinned Minimal Mistakes version found)')
            url='https://raw.githubusercontent.com/mmistakes/minimal-mistakes/'+match[1]+'/_includes/page__hero.html'
            print('Reading pinned theme:',url)
            try:
                with urlopen(url,timeout=20) as r: theme=r.read().decode('utf8')
            except OSError as exc:
                p.error(f'{exc}; download {url} and supply --hero PATH. No edits written.')
    if 'anc_asset_base' not in theme:
        # Replace only asset URLs in captions, before markdownify. Keep other filters.
        expr=r'({{\-?\s*page\.header\.caption)(\s*\|\s*markdownify\b)'
        new,n=re.subn(expr,lambda m:m[1]+''' | replace: '](/assets/', anc_asset_base'''+m[2],theme)
        if not n: p.error('unrecognized page__hero.html caption expression. No edits written; check theme version.')
        new="""{% assign anc_asset_base = '/assets/' | relative_url | prepend: '](' %}\n"""+new
        plan(hero,before,new,{'caption override':n})
    else:
        print('Caption override already installed.')
for msg in reviews: print('Review:',msg)
print(f'{"Applying" if args.apply else "Preview"}: {len(edits)} files; {dict(totals)}')
if not args.apply:
    print('No writes. Use --diff for full changes, --apply to write.')
else:
    for f,(old,new) in edits.items():
        if (read(f) if f.exists() else '')!=old: p.error(f'{f} changed since scan: rerun')
    for f,(old,new) in edits.items():
        f.parent.mkdir(parents=True,exist_ok=True)
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(dir=f.parent,delete=False) as out:
                tmp=Path(out.name)
                out.write(new.encode('utf8'))
            tmp.chmod(f.stat().st_mode & 0o777 if f.exists() else 0o644)
            os.replace(tmp,f)
        finally:
            if tmp and tmp.exists(): tmp.unlink()
    print('Review git status --short, including any new _includes/page__hero.html.')
