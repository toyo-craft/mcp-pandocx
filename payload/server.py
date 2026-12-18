"""Configured launcher for upstream mcp-pandoc; stdout is MCP JSON-RPC only."""
import asyncio
import contextlib
import os
from pathlib import Path
import sys
import tempfile
import pypandoc
from mcp_pandoc import server as upstream
from office_svg import complete_svg

ROOT = Path(__file__).resolve().parent
os.environ['PYTHONUTF8'] = '1'
os.environ['PYPANDOC_PANDOC'] = pypandoc.get_pandoc_path()
original_handler = upstream.handle_call_tool
original_tools = upstream.handle_list_tools
original_convert_file = pypandoc.convert_file
upstream.server.name = 'pandocx'
upstream.server.title = 'PandocX MCP'
upstream.server.version = '1.2.0'

def convert_file(source_file, to, **kwargs):
    # Resolve relative Markdown images against the input document, not client cwd.
    extra = list(kwargs.pop('extra_args', []))
    extra += ['--resource-path', str(Path(source_file).resolve().parent) + os.pathsep + os.getcwd()]
    return original_convert_file(source_file, to, extra_args=extra, **kwargs)

pypandoc.convert_file = convert_file

async def tools():
    result = await original_tools()
    result[0].input_schema['properties']['output_format']['enum'].append('xlsx')
    result[0].description += (
        '\nOffice SVG profile: DOCX/PPTX automatically use SVG/PlantUML/Mermaid filters. '
        'PPTX defaults to slide-level 2. SVG originals and PNG fallbacks are embedded. '
        'Use absolute input_file/output_file paths and reference_doc for templates. '
        'XLSX accepts Markdown input, splits H1 headings into sheets, writes editable cells '
        'and embeds SVG with PNG fallbacks. XLSX requires output_file; reference_doc is not supported.'
    )
    return result

async def handle(name, arguments):
    args = dict(arguments or {})
    if name == 'convert-contents' and args.get('output_format') == 'xlsx':
        from excel_writer import convert_xlsx
        with contextlib.redirect_stdout(sys.stderr):
            return convert_xlsx(args)
    office = name == 'convert-contents' and args.get('output_format') in ('docx', 'pptx')
    if office and not args.get('defaults_file'):
        args['defaults_file'] = str(ROOT / 'config' / ('pptx.yaml' if args['output_format'] == 'pptx' else 'office.yaml'))
    # Use an intermediate output so errors cannot leave an apparently successful file.
    destination = Path(args['output_file']).resolve() if office and args.get('output_file') else None
    if destination:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='pandoc-', dir=destination.parent) as work:
            temporary = Path(work) / destination.name
            args['output_file'] = str(temporary)
            with contextlib.redirect_stdout(sys.stderr):
                result = await original_handler(name, args)
                count = complete_svg(temporary)
            temporary.replace(destination)
            for item in result:
                if hasattr(item, 'text'):
                    item.text = item.text.replace(str(temporary), str(destination)) + f' (SVG references: {count})'
            return result
    with contextlib.redirect_stdout(sys.stderr):
        return await original_handler(name, args)

upstream.handle_list_tools = tools
upstream.handle_call_tool = handle
if __name__ == '__main__':
    asyncio.run(upstream.main())
