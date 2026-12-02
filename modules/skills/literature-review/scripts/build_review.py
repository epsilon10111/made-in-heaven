#!/usr/bin/env python3
"""将 Markdown 底稿和逐处证据清单打包为离线 HTML；仅需 Python 3.10+ 标准库。"""
import argparse
import base64
import hashlib
import html
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

TEMPLATE = Path(__file__).resolve().parents[1] / 'assets/report_template.html'
TOKENS = re.compile(r'\*\*(.+?)\*\*|`([^`]+)`|\[([^\]]+)\]\(([^)]+)\)')
SEPARATOR = re.compile(r'[|\-: ]+')
MIMES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
         '.webp': 'image/webp', '.gif': 'image/gif'}
esc = html.escape


def require(condition, message):
    if not condition:
        raise ValueError(message)


def web_url(value):
    parsed = urlsplit(value)
    require(parsed.scheme in ('http', 'https') and parsed.netloc, f'无效原文链接：{value}')


class Plain(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.ignore = [], 0

    def handle_starttag(self, tag, attrs):
        if tag == 'sup':
            self.ignore += 1

    def handle_endtag(self, tag):
        if tag == 'sup':
            self.ignore -= 1

    def handle_data(self, value):
        if not self.ignore:
            self.parts.append(value)


def plain(markup):
    parser = Plain()
    parser.feed(markup)
    return ''.join(parser.parts)


class Review:
    def __init__(self, manifest):
        self.root = manifest.resolve().parent
        self.data = json.loads(manifest.read_text(encoding='utf-8'))
        self.source = self.file(self.data['document'])
        require(self.source.suffix == '.md', 'document 必须指向 Markdown 底稿')
        self.raw = self.source.read_bytes()
        self.text = self.raw.decode('utf-8')
        self.blocks, self.local_files, self.sections = {}, {}, []
        self.images, self.sources, self.aliases, self.used = {}, {}, {}, set()
        self.data.setdefault('citations', {})
        self.data.setdefault('verification_notes', [])
        require(self.data.get('as_of'), '请填写证据快照日期 as_of')
        for number, source in enumerate(self.data['sources'], 1):
            sid = source['id']
            require(re.fullmatch(r'[a-z0-9][a-z0-9-]*', sid), f'无效来源 ID：{sid}')
            require(sid not in self.sources, f'重复来源：{sid}')
            source['number'] = number
            self.sources[sid] = source
            for field in ('name', 'title', 'status', 'version', 'depth', 'note'):
                require(source.get(field), f'{sid} 缺少 {field}；未知请明确标注')
            for field in ('work', 'highlight', 'basis'):
                require(source.get('brief', {}).get(field), f'{sid} 缺少论文概述 brief.{field}')
            for field in ('url', 'pdf'):
                if source.get(field):
                    web_url(source[field])
            for alias in source.get('aliases', [source['name']]):
                require(alias and alias not in self.aliases, f'空或重复的来源别名：{alias}')
                self.aliases[alias] = sid
            keys = set()
            require(source['evidence'], f'{sid} 缺少证据条目')
            for evidence in source['evidence']:
                key = evidence['key']
                require(re.fullmatch(r'[a-z0-9][a-z0-9-]*', key) and key not in keys, f'{sid} 证据 key 无效或重复')
                keys.add(key)
                for field in ('label', 'summary', 'locator'):
                    require(evidence.get(field), f'{sid}/{key} 缺少 {field}')
                if evidence.get('quote'):
                    require(evidence.get('quote_locator'), f'{sid}/{key} 摘录缺少独立定位')
                if evidence.get('anchor'):
                    require(evidence['anchor'].startswith('#'), f'{sid}/{key} anchor 必须是 # 锚点')
                if evidence.get('pdf_page'):
                    require(type(evidence['pdf_page']) is int and evidence['pdf_page'] > 0, 'pdf_page 必须为正整数')
                if evidence.get('figure'):
                    require(evidence.get('figure_locator'), f'{sid}/{key} 图像缺少独立定位')
                    path = self.file(evidence['figure'])
                    require(path.suffix.lower() in MIMES, '请将原图导出为 PNG/JPEG/WebP/GIF，保留图内内容')
                    self.images[evidence['figure']] = 'data:' + MIMES[path.suffix.lower()] + ';base64,' + base64.b64encode(path.read_bytes()).decode()
        self.names = re.compile('|'.join(map(re.escape, sorted(self.aliases, key=len, reverse=True))) or r'(?!)')
        for block, mapping in self.data['citations'].items():
            require(re.fullmatch(r'L[1-9][0-9]*', block), f'无效行号：{block}')
            for sid, key in mapping.items():
                require(sid in self.sources and key in {e['key'] for e in self.sources[sid]['evidence']}, f'{block} 引用了不存在的证据：{sid}/{key}')
        note_ids = set()
        for note in self.data['verification_notes']:
            require(note['id'] not in note_ids and note.get('title') and note.get('text'), '核对备注需要唯一 ID、标题与内容')
            note_ids.add(note['id'])
            require(all(sid in self.sources for sid in note['sources']), '核对备注引用未知来源')
        self.validate_markdown()

    def file(self, name, relative_to=None):
        path = ((relative_to or self.root) / name).resolve()
        require(path.is_relative_to(self.root) and path.is_file(), f'文件缺失或超出清单目录：{name}')
        return path

    def validate_markdown(self):
        # shortcut: 沿用参考报告的 Markdown 子集；复杂文档应在任务副本接入完整解析器，不能静默丢段。
        unsupported = re.compile(r'^(?:\s*```|\s*~~~|\s{2,}[-*+] |\s{2,}\d+\. |\t|#{4,} |<|\[\^)|!\[|\\\|')
        for line, value in enumerate(self.text.splitlines(), 1):
            require(not unsupported.search(value), f'L{line} 超出当前 Markdown 子集，请适配解析器后再生成')
        titles = [line[2:] for line in self.text.splitlines() if line.startswith('# ')]
        require(len(titles) == 1, '需要且只允许一个 # 主标题')
        self.title = plain(self.inline(titles[0], None, False))

    def context_for(self, sid, block):
        evidence = self.sources[sid]['evidence']
        key = self.data['citations'].get(block, {}).get(sid)
        require(key or len(evidence) == 1, f'{block}/{sid} 有多个证据位置；请显式设置 citations，不能猜测')
        return key or evidence[0]['key']

    def annotate(self, value, block):
        out, pos = [], 0
        for match in self.names.finditer(value):
            out.append(esc(value[pos:match.start()]))
            sid = self.aliases[match.group()]
            source = self.sources[sid]
            context = self.context_for(sid, block)
            self.used.add((block, sid))
            out.append(f'<button class="cite" data-ref="{sid}" data-context="{context}" data-block="{block}" aria-label="查看 {esc(match.group())} 的相关证据">{esc(match.group())}<sup aria-hidden="true">[{source["number"]}]</sup></button>')
            pos = match.end()
        return ''.join(out) + esc(value[pos:])

    def inline(self, value, block, citations=True):
        out, pos = [], 0
        for match in TOKENS.finditer(value):
            before = value[pos:match.start()]
            out.append(self.annotate(before, block) if citations else esc(before))
            if match[1] is not None:
                out.append('<strong>' + self.inline(match[1], block, citations) + '</strong>')
            elif match[2] is not None:
                out.append('<code>' + esc(match[2]) + '</code>')
            else:
                label, url = match[3], match[4]
                if urlsplit(url).scheme:
                    web_url(url)
                    if citations and label in self.aliases:
                        out.append(self.annotate(label, block))
                    else:
                        out.append(f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(label)}</a>')
                else:
                    path = self.file(url, self.source.parent)
                    require(path.suffix in ('.md', '.txt'), '本地文档链接仅内嵌明确链接的 Markdown 或 TXT 文件')
                    key = path.relative_to(self.root).as_posix()
                    self.local_files[key] = path.read_text(encoding='utf-8')
                    out.append(f'<button class="local-link" data-local="{esc(key)}">{esc(label)}</button>')
            pos = match.end()
        return ''.join(out) + (self.annotate(value[pos:], block) if citations else esc(value[pos:]))

    def fragment(self, value, line, section):
        key = f'L{line}'
        self.blocks[key] = {'text': value, 'line': line, 'section': section}
        rendered = self.inline(value, key)
        expected = plain(self.inline(value, key, False))
        require(plain(rendered) == expected, f'{key} 注入引用后正文发生变化')
        self.blocks[key].update(plain=expected, html=rendered)
        return rendered

    @staticmethod
    def trace(line):
        return f'<button class="trace" data-original="L{line}" aria-label="核对底稿第 {line} 行">L{line} ↗</button>'

    def remarks(self, line):
        return ''.join(f'<button class="note-link" data-note="{esc(n["id"])}">核对备注 ↗</button>' for n in self.data['verification_notes'] if line in n.get('lines', []))

    def render(self):
        out, section, section_open, sub_open, list_kind = [], '导读', False, False, None
        lines = self.text.splitlines()
        i = 0

        def close_list():
            nonlocal list_kind
            if list_kind:
                out.append(f'</{list_kind}>')
                list_kind = None

        while i < len(lines):
            line, n = lines[i], i + 1
            if not line.strip() or line == '---':
                close_list()
                i += 1
                continue
            if line.startswith('# '):
                rendered = self.fragment(line[2:], n, section)
                self.title_html = rendered
                i += 1
                continue
            if line.startswith('## '):
                close_list()
                if sub_open:
                    out.append('</div>')
                    sub_open = False
                if section_open:
                    out.append('</section>')
                section = line[3:]
                sid = f'section-{len(self.sections) + 1}'
                self.sections.append((sid, plain(self.inline(section, f'L{n}', False))))
                out.append(f'<section id="{sid}" class="doc-section"><div class="section-top"><span class="eyebrow">原文 · {len(self.sections):02d}</span>{self.trace(n)}</div><h2>{self.fragment(section, n, section)}</h2>')
                section_open = True
            elif line.startswith('### '):
                close_list()
                if sub_open:
                    out.append('</div>')
                out.append(f'<div class="direction"><h3>{self.fragment(line[4:], n, section)}{self.trace(n)}</h3>')
                sub_open = True
            elif line.startswith('|'):
                close_list()
                out.append(f'<div class="table-wrap" tabindex="0" role="region" aria-label="{esc(section)}的原文表格"><table>')
                rownum, width = 0, None
                while i < len(lines) and lines[i].startswith('|'):
                    raw = lines[i]
                    if SEPARATOR.fullmatch(raw):
                        i += 1
                        continue
                    cells = [cell.strip() for cell in raw.strip('|').split('|')]
                    width = width or len(cells)
                    require(len(cells) == width, f'L{i+1} 表格列数不一致')
                    key = f'L{i+1}'
                    self.fragment(' | '.join(cells), i + 1, section)
                    tag = 'th' if rownum == 0 else 'td'
                    out.append(f'<tr data-fragment="{key}">')
                    for j, cell in enumerate(cells):
                        extra = self.trace(i + 1) + self.remarks(i + 1) if j == len(cells) - 1 else ''
                        out.append(f'<{tag}>{self.inline(cell, key)}{extra}</{tag}>')
                    out.append('</tr>')
                    rownum += 1
                    i += 1
                out.append('</table></div>')
                continue
            else:
                item = re.match(r'([-*+] |\d+\. )(.*)', line)
                if item:
                    kind = 'ol' if item[1][0].isdigit() else 'ul'
                    if list_kind != kind:
                        close_list()
                        out.append(f'<{kind}>')
                        list_kind = kind
                    value = f' value="{int(item[1][:-2])}"' if kind == 'ol' else ''
                    out.append(f'<li{value} data-fragment="L{n}">{self.fragment(item[2], n, section)}{self.trace(n)}{self.remarks(n)}</li>')
                else:
                    close_list()
                    quote = line.startswith('> ')
                    value, tag = (line[2:], 'blockquote') if quote else (line, 'p')
                    out.append(f'<{tag} data-fragment="L{n}">{self.fragment(value, n, section)}{self.trace(n)}{self.remarks(n)}</{tag}>')
            i += 1
        close_list()
        if sub_open:
            out.append('</div>')
        if section_open:
            out.append('</section>')
        expected = {i+1 for i, line in enumerate(lines) if line.strip() and line != '---' and not SEPARATOR.fullmatch(line)}
        require({b['line'] for b in self.blocks.values()} == expected, '存在未被保留的正文行')
        for block, mapping in self.data['citations'].items():
            for sid in mapping:
                require((block, sid) in self.used, f'{block}/{sid} 的引用映射没有对应正文；检查行号漂移')
        for note in self.data['verification_notes']:
            require(all(f'L{n}' in self.blocks for n in note.get('lines', [])), '核对备注行号不存在')
        return '\n'.join(out)

    def build(self):
        body = self.render()
        decision = ''
        if self.data.get('decision_line'):
            key = f'L{self.data["decision_line"]}'
            require(key in self.blocks, 'decision_line 不存在')
            decision = f'<div class="decision-banner"><div><div class="eyebrow">原文判断 / 建议 · {key}</div><p>{self.blocks[key]["html"]}</p></div><button class="quiet" data-original="{key}">对照底稿 ↗</button></div>'
        payload = dict(self.data, blocks=self.blocks, images=self.images, original=self.text,
                       local_files=self.local_files, source_sha256=hashlib.sha256(self.raw).hexdigest())
        nav = self.sections + [('references', '引用')]
        values = {
            'TITLE': esc(self.title), 'HEADING': self.title_html, 'DATE': esc(self.data['as_of']),
            'INTRO': esc(self.data.get('intro', '阅读文献中的证据、判断与研究方向；点击引用即可核对相关原文与图表。')),
            'NAV': ''.join(f'<a href="#{sid}"><span>{i:02d}</span>{esc(title)}</a>' for i, (sid, title) in enumerate(nav, 1)),
            'STATS': f'<span>{len(self.sources)} 篇引用</span><span>{len(self.sections)} 个章节</span><span>{len(self.images)} 张原图</span>',
            'DECISION': decision, 'BODY': body, 'SOURCE_COUNT': str(len(self.sources)),
            'NOTES_HIDDEN': '' if self.data['verification_notes'] else 'hidden',
            'NOTE_COUNT': str(len(self.data['verification_notes'])), 'DOCUMENT': esc(self.data['document']),
            'FOOTNOTE': esc(self.data.get('footnote', '证据的查阅范围与限制见各引用侧栏。')),
            'PAYLOAD': json.dumps(payload, ensure_ascii=False).replace('<', '\\u003c'),
        }
        template = TEMPLATE.read_text(encoding='utf-8').replace('<h1>__TITLE__</h1>', '<h1>__HEADING__</h1>')
        return re.sub(r'__([A-Z_]+)__', lambda match: values[match[1]], template)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path, help='JSON 清单；所有输入文件必须位于其目录内')
    parser.add_argument('output', type=Path, help='新建的 .html 输出路径；不覆盖已有文件')
    args = parser.parse_args()
    try:
        require(args.output.suffix.lower() == '.html', '输出文件必须为 .html')
        review = Review(args.manifest)
        result = review.build()
        with args.output.open('x', encoding='utf-8') as handle:
            handle.write(result)
        print(f'{args.output.resolve()}\n保留 {len(review.blocks)} 个内容块；{len(review.sources)} 篇引用；{len(review.images)} 张内嵌原图。')
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(1, f'生成失败：{error}\n')


if __name__ == '__main__':
    main()
