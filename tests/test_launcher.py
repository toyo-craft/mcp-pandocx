"""Real MCP handshake and conversions through the stable PowerShell launcher."""
import argparse
import asyncio
from pathlib import Path
import sys
import json
from zipfile import ZipFile
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clients import entry

async def main(root):
    active = json.loads((root/'state.json').read_text(encoding='utf-8'))['active']
    sample = root/'releases'/active/'tests/sample.md'
    async with stdio_client(StdioServerParameters(**entry(root))) as (read, write):
        async with ClientSession(read, write) as session:
            initialized = await session.initialize()
            assert initialized.server_info.name == 'pandocx'
            tools = await session.list_tools()
            assert 'xlsx' in tools.tools[0].input_schema['properties']['output_format']['enum']
            for fmt in ('docx', 'pptx', 'xlsx'):
                output = root/('launcher-test.'+fmt)
                result = await session.call_tool('convert-contents', {
                    'input_file': str(sample), 'input_format': 'markdown',
                    'output_format': fmt, 'output_file': str(output)}, read_timeout_seconds=300)
                assert not result.is_error, result
                assert output.is_file()
                with ZipFile(output) as archive:
                    assert sum(name.endswith('.svg') for name in archive.namelist()) == 6
                print('Stable launcher:', fmt, 'passed', flush=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--root', type=Path, required=True)
    asyncio.run(main(parser.parse_args().root.resolve()))
