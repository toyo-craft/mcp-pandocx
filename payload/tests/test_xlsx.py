"""MCP Excel integration checks, independent of DOCX/PPTX regression tests."""
import asyncio
import json
from pathlib import Path
import posixpath
from zipfile import ZipFile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
S = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
SVG = 'http://schemas.microsoft.com/office/drawing/2016/SVG/main'
XDR = 'http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing'

def verify(path, expected_images=None):
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        names = set(archive.namelist())
        roots = {name: ET.fromstring(archive.read(name)) for name in names if name.endswith(('.xml', '.rels'))}
        if expected_images:
            assert any(el.get('Extension') == 'svg' and el.get('ContentType') == 'image/svg+xml'
                       for el in roots['[Content_Types].xml'])
        for name, root in roots.items():
            if not name.endswith('.rels'): continue
            directory = '' if name == '_rels/.rels' else posixpath.dirname(posixpath.dirname(name))
            ids = set()
            for rel in root:
                assert rel.get('Id') not in ids
                ids.add(rel.get('Id'))
                if rel.get('TargetMode') == 'External': continue
                target = posixpath.normpath(posixpath.join(directory, rel.get('Target'))).lstrip('/')
                assert target in names, (name, target)
        refs = 0
        for name, root in roots.items():
            if not name.startswith('xl/drawings/drawing') or not name.endswith('.xml'): continue
            directory, base = posixpath.split(name)
            rels = {el.get('Id'): el for el in roots[posixpath.join(directory, '_rels', base+'.rels')]}
            previous_end = -1
            for anchor in root:
                start = int(anchor.find(f'{{{XDR}}}from/{{{XDR}}}row').text)
                assert start >= previous_end, 'Image anchors overlap'
                end = anchor.find(f'{{{XDR}}}to/{{{XDR}}}row')
                if end is not None: previous_end = int(end.text)
            for blip in root.iter(f'{{{A}}}blip'):
                svg = blip.find(f'.//{{{SVG}}}svgBlip')
                assert svg is not None
                for el, ext in ((blip, '.png'), (svg, '.svg')):
                    target = rels[el.get(f'{{{R}}}embed')].get('Target')
                    full = posixpath.normpath(posixpath.join(directory, target))
                    assert full.endswith(ext) and full in names
                refs += 1
        if expected_images is not None: assert refs == expected_images, refs
        sheets = [el.get('name') for el in roots['xl/workbook.xml'].findall(f'.//{{{S}}}sheet')]
        strings = [''.join(el.itertext()) for el in roots.get('xl/sharedStrings.xml', ET.Element('empty')).findall(f'{{{S}}}si')]
        for name, root in roots.items():
            if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'):
                assert not list(root.iter(f'{{{S}}}f')), 'Unexpected formula'
        return {'sheets': sheets, 'strings': strings, 'svg_references': refs,
                'svg_files': sum(n.startswith('xl/media/') and n.endswith('.svg') for n in names)}

async def main():
    entry = json.loads((ROOT/'mcp-config.json').read_text(encoding='utf-8'))['mcpServers']['pandocx']
    async with stdio_client(StdioServerParameters(**entry)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            catalog = await session.list_tools()
            assert 'xlsx' in catalog.tools[0].input_schema['properties']['output_format']['enum']
            async def convert(name, **args):
                path = ROOT/'tests'/name
                result = await session.call_tool('convert-contents', dict(output_format='xlsx', output_file=str(path), **args), read_timeout_seconds=300)
                assert not result.is_error, result
                return path
            sample = await convert('sample.xlsx', input_file=str(ROOT/'tests/sample.md'), input_format='markdown')
            result = verify(sample, 7)
            assert result['svg_files'] == 6
            assert result['sheets'] == ['変換検証']
            for phrase in ('名前', '確認済み', '項目一：交通費'):
                assert any(phrase in value for value in result['strings']), phrase
            print('XLSX: all 7 image notations, SVG/PNG references and Japanese cells passed.', flush=True)
            edge_text = '''前文です。

# 重複/名前

=1+1

## 節

3. 番号付き
4. 次の項目

- 箇条書き

| コード | 文字列 |
| --- | --- |
| 00123 | =SUM(A1:A2) |

[リンク](https://example.com/)

```python
print("日本語")
```

# 重複/名前

二枚目

# とても長い日本語のシート名が三十一文字を超えた場合でも安全に切り詰めます

長い名前
'''
            edge = await convert('xlsx-edge-cases.xlsx', contents=edge_text, defaults_file=str(ROOT/'config/xlsx.yaml'))
            checked = verify(edge, 0)
            assert checked['sheets'][:3] == ['Sheet1', '重複_名前', '重複_名前 (2)']
            assert all(len(name.encode('utf-16-le')) <= 62 for name in checked['sheets'])
            assert '=1+1' in checked['strings'] and '=SUM(A1:A2)' in checked['strings']
            assert '00123' in checked['strings']
            assert any('3. 番号付き' in value for value in checked['strings'])
            with ZipFile(edge) as archive:
                assert any(b'https://example.com/' in archive.read(n) for n in archive.namelist() if n.endswith('.rels'))
            print('XLSX: sheet names, preamble, lists, editable table, code, hyperlinks and literal formulas passed.', flush=True)
            plain = await convert('xlsx-no-headings.xlsx', contents='見出しなしの日本語本文')
            assert verify(plain)['sheets'] == ['Sheet1']
            plain.unlink()
            original = sample.read_bytes()
            for invalid in ({'contents': '```mermaid\ninvalid !!!\n```'},
                            {'contents': '![missing](does-not-exist.svg)'},
                            {'contents': 'text', 'reference_doc': str(ROOT/'templates/japanese-reference.docx')}):
                response = await session.call_tool('convert-contents', dict(output_format='xlsx', output_file=str(sample), **invalid), read_timeout_seconds=300)
                assert response.is_error, response
                assert sample.read_bytes() == original
            print('XLSX: invalid diagrams, missing images and unsupported templates return errors without replacing output.', flush=True)
    result.pop('strings')
    report = dict(timestamp=datetime.now(timezone.utc).isoformat(), sample=result,
                  edge_cases_passed=True, existing_output_preserved=True,
                  excel_repair_warning='not verified in Excel', vector_zoom='not verified in Excel')
    (ROOT/'tests/xlsx-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

if __name__ == '__main__': asyncio.run(main())
