#!/usr/bin/env python3
"""在临时目录检查正文保留、逐处映射和输入边界；不读取真实研究资料。"""
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from build_review import Review


def main():
    with tempfile.TemporaryDirectory(prefix='literature-review-check-') as folder:
        root = Path(folder)
        text = '# 独立示例\n\n## 证据\n\nAlpha 方法尚未证明普遍有效。\n\n## 决策\n\n主线选 B，成本高，需保留失败记录。\n\n| 来源 | 结论 |\n| --- | --- |\n| Alpha | **结果有限** |\n\n3. 先验证前提。\n4. 再决定投入。\n'
        (root / 'source.md').write_text(text, encoding='utf-8')
        evidence = {'key': 'method', 'label': '方法', 'summary': '仅作示例', 'locator': '§2'}
        source = {'id': 'alpha', 'name': 'Alpha', 'title': 'Synthetic fixture',
                  'status': '虚构示例', 'version': 'v1', 'depth': '示例', 'note': '未作实证',
                  'url': 'https://example.org/paper', 'aliases': ['Alpha'],
                  'brief': {'work': '检验引用交互。', 'highlight': '对照两处不同证据。', 'basis': '虚构示例'},
                  'evidence': [evidence, dict(evidence, key='result', label='结果')]}
        data = {'document': 'source.md', 'as_of': '2026-01-01', 'decision_line': 9,
                'sources': [source], 'citations': {'L5': {'alpha': 'method'}, 'L13': {'alpha': 'result'}}}
        manifest = root / 'review.json'

        def build(value):
            manifest.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
            review = Review(manifest)
            return review, review.build()

        review, output = build(data)
        assert review.blocks['L9']['text'] == '主线选 B，成本高，需保留失败记录。'
        assert review.text == text and len(review.sections) == 2
        assert 'data-context="method" data-block="L5"' in output
        assert 'data-context="result" data-block="L13"' in output
        assert '<li value="3"' in output
        payload = json.loads(output.split('<script type="application/json" id="report-data">')[1].split('</script>')[0])
        assert payload['original'].encode() == (root / 'source.md').read_bytes()
        assert payload['source_sha256'] and payload['sources'][0]['number'] == 1
        assert payload['sources'][0]['brief'] == source['brief']

        def fails(value, expected):
            try:
                build(value)
            except ValueError as error:
                assert expected in str(error), error
            else:
                raise AssertionError('错误输入没有被拒绝')

        bad = copy.deepcopy(data)
        del bad['sources'][0]['brief']['work']
        fails(bad, 'brief.work')
        bad = copy.deepcopy(data)
        del bad['citations']['L5']
        fails(bad, '显式设置 citations')
        bad = copy.deepcopy(data)
        bad['citations']['L7'] = {'alpha': 'method'}
        fails(bad, '没有对应正文')
        bad = copy.deepcopy(data)
        bad['sources'][0]['url'] = 'javascript:alert(1)'
        fails(bad, '无效原文链接')
        bad = copy.deepcopy(data)
        bad['document'] = '../outside.md'
        fails(bad, '文件缺失或超出清单目录')
        hostile = copy.deepcopy(data)
        hostile['sources'][0]['evidence'][0]['summary'] = '</script><script>alert(1)</script>'
        _, output = build(hostile)
        assert '</script><script>alert(1)' not in output and '\\u003c/script>' in output
        (root / 'source.md').write_text(text + '\n  - 不支持的嵌套列表\n', encoding='utf-8')
        fails(data, '超出当前 Markdown 子集')
        (root / 'source.md').write_text(text, encoding='utf-8')
        build(data)
        destination = root / 'report.html'
        command = [sys.executable, str(Path(__file__).with_name('build_review.py')), str(manifest), str(destination)]
        subprocess.run(command, check=True, capture_output=True)
        original_output = destination.read_bytes()
        retry = subprocess.run(command, capture_output=True)
        assert retry.returncode != 0 and destination.read_bytes() == original_output
        assert (root / 'source.md').read_bytes() == text.encode()
        print('通过：正文保留、逐处证据、原文嵌入、错误输入拒绝、脚本转义与防覆盖。')


if __name__ == '__main__':
    main()
