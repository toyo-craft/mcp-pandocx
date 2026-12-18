"""End-to-end MCP conversion and Office relationship verification."""
import asyncio
import json
from pathlib import Path
import posixpath
import sys
from zipfile import ZipFile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from office_svg import A, R, SVG, CT

def verify(path):
    with ZipFile(path) as archive:
        names = archive.namelist()
        svgs = [name for name in names if '/media/' in name and name.endswith('.svg')]
        pngs = [name for name in names if '/media/' in name and name.endswith('.png')]
        assert len(svgs) == 6, (path, svgs)
        assert len(pngs) >= 6, (path, pngs)
        # Every drawing has both a valid PNG reference and SVG extension.
        references = 0
        for name in names:
            if not name.endswith('.xml') or '/_rels/' in name:
                continue
            root = ET.fromstring(archive.read(name))
            blips = list(root.iter(f'{{{A}}}blip'))
            if not blips:
                continue
            directory, base = posixpath.split(name)
            relname = posixpath.join(directory, '_rels', base + '.rels')
            rels = {el.get('Id'): el for el in ET.fromstring(archive.read(relname))}
            for blip in blips:
                extension = blip.find(f'.//{{{SVG}}}svgBlip')
                if extension is None:
                    continue
                for element, suffix in ((blip, '.png'), (extension, '.svg')):
                    target = rels[element.get(f'{{{R}}}embed')].get('Target')
                    full = posixpath.normpath(posixpath.join(directory, target))
                    assert full in names and full.endswith(suffix), (name, full)
                references += 1
        assert references == 7, (path, references)
        all_text = '\n'.join(archive.read(n).decode('utf-8') for n in names if n.endswith('.xml'))
        assert '日本語の本文です。' in all_text
        assert '確認済み' in all_text
        assert '項目一：交通費' in all_text
        for name in svgs:
            svg = archive.read(name).decode('utf-8-sig')
            ET.fromstring(svg)
            assert '<foreignObject' not in svg
        svg_content = '\n'.join(archive.read(n).decode('utf-8-sig') for n in svgs)
        for phrase in ('日本語の要求', '入力', '日本語の入力', 'コード内の日本語SVG', '直接記述の図', 'SVG 日本語'):
            assert phrase in svg_content, phrase
        if path.suffix == '.docx':
            doc = archive.read('word/document.xml').decode('utf-8')
            assert '<w:tbl' in doc and '<w:numPr' in doc
        else:
            assert any(b'<a:tbl' in archive.read(n) for n in names if n.startswith('ppt/slides/slide') and n.endswith('.xml'))
        return {'file': path.name, 'svg_files': len(svgs), 'png_files': len(pngs), 'svg_references': references}

async def main():
    entry = json.loads((ROOT / 'mcp-config.json').read_text(encoding='utf-8'))['mcpServers']['pandocx']
    params = StdioServerParameters(**entry, cwd=str(ROOT.parent))
    results = []
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            initialized = await session.initialize()
            catalog = await session.list_tools()
            assert any(tool.name == 'convert-contents' for tool in catalog.tools)
            print('MCP initialized; convert-contents discovered.', flush=True)
            for fmt in ('docx', 'pptx'):
                path = ROOT / 'tests' / f'sample.{fmt}'
                response = await session.call_tool('convert-contents', {
                    'input_file': str(ROOT / 'tests' / 'sample.md'),
                    'input_format': 'markdown', 'output_format': fmt,
                    'output_file': str(path),
                    'defaults_file': str(ROOT / 'config' / ('pptx.yaml' if fmt == 'pptx' else 'office.yaml'))
                }, read_timeout_seconds=300)
                assert not response.is_error, response
                print([item.text for item in response.content if hasattr(item, 'text')], flush=True)
                results.append(verify(path))
                print(f'{fmt}: Office package checks passed.', flush=True)
                templated = ROOT / 'tests' / f'templated.{fmt}'
                response = await session.call_tool('convert-contents', {
                    'input_file': str(ROOT / 'tests' / 'sample.md'),
                    'input_format': 'markdown', 'output_format': fmt,
                    'output_file': str(templated),
                    'reference_doc': str(ROOT / 'templates' / f'japanese-reference.{fmt}')
                }, read_timeout_seconds=300)
                assert not response.is_error, response
                template_result = verify(templated)
                with ZipFile(templated) as archive:
                    if fmt == 'docx':
                        styles = ET.fromstring(archive.read('word/styles.xml'))
                        w = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
                        color = styles.find(f'.//{{{w}}}style[@{{{w}}}styleId="Heading1"]/{{{w}}}rPr/{{{w}}}color')
                        assert color.get(f'{{{w}}}val') == '147D92'
                    else:
                        themes = [archive.read(n).decode() for n in archive.namelist() if n.startswith('ppt/theme/') and n.endswith('.xml')]
                        assert any('147D92' in theme for theme in themes)
                template_result['template_applied'] = True
                template_result['automatic_defaults'] = True
                results.append(template_result)
                print(f'{fmt}: reference template and automatic defaults passed.', flush=True)
            # A diagram error must not replace a previously successful output.
            original = (ROOT / 'tests' / 'sample.docx').read_bytes()
            response = await session.call_tool('convert-contents', {
                'contents': '```mermaid\nthis is invalid diagram syntax !!!\n```',
                'input_format': 'markdown', 'output_format': 'docx',
                'output_file': str(ROOT / 'tests' / 'sample.docx')
            }, read_timeout_seconds=300)
            assert response.is_error
            assert (ROOT / 'tests' / 'sample.docx').read_bytes() == original
            print('Rendering failure returns MCP error and preserves existing output.', flush=True)
            inline = ROOT / 'tests' / 'inline.docx'
            response = await session.call_tool('convert-contents', {
                'contents': '本文 <svg xmlns="http://www.w3.org/2000/svg" width="360" height="80"><text x="10" y="40">日本語 &amp; SVG</text></svg> 本文',
                'output_format': 'docx', 'output_file': str(inline)
            }, read_timeout_seconds=300)
            assert not response.is_error, response
            with ZipFile(inline) as archive:
                svg_name = next(n for n in archive.namelist() if n.endswith('.svg'))
                assert '日本語 & SVG' in ''.join(ET.fromstring(archive.read(svg_name)).itertext())
            from office_svg import complete_svg
            assert complete_svg(inline) == 1
            inline.unlink()
            print('Inline SVG entities and already-complete SVG references passed.', flush=True)
    report = {'timestamp': datetime.now(timezone.utc).isoformat(), 'results': results,
              'render_error_preserves_output': True,
              'inline_svg_entities': True, 'svg_completion_idempotent': True,
              'office_visual_inspection': 'not verified'}
    (ROOT / 'tests' / 'verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

if __name__ == '__main__':
    asyncio.run(main())
