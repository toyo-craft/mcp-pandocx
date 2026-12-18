"""Generate machine-specific defaults and MCP configuration examples."""
import json
import hashlib
from pathlib import Path
import shutil
import yaml

ROOT = Path(__file__).resolve().parent

def configure():
    java, node, uv = (shutil.which(name) for name in ('java', 'node', 'uv'))
    if not all((java, node, uv)):
        raise SystemExit('java, node and uv must be installed and available on PATH')
    office = {
        'from': 'markdown+raw_html',
        'filters': [{'type': 'lua', 'path': str(ROOT / 'filters' / name)}
                    for name in ('svg.lua', 'diagram.lua', 'verify.lua')],
        'metadata': {'lang': 'ja-JP', 'diagram': {
            'cache': True, 'cache-dir': str(ROOT / '.cache' / 'diagrams'),
            'engine': {
                'plantuml': {'mime-type': 'image/svg+xml', 'execpath': [
                    java, '-Djava.awt.headless=true', '-Dfile.encoding=UTF-8',
                    '-jar', str(ROOT / 'vendor' / 'plantuml.jar'), '-Playout=smetana']},
                'mermaid': {'mime-type': 'image/svg+xml', 'execpath': [
                    node, str(ROOT / 'node_modules' / '@mermaid-js' / 'mermaid-cli' / 'src' / 'cli.js'),
                    '--configFile', str(ROOT / 'config' / 'mermaid.json'), '--backgroundColor', 'transparent']}
            }
        }}
    }
    signature = hashlib.sha256(
        json.dumps(office, sort_keys=True).encode('utf-8')
        + (ROOT / 'config' / 'mermaid.json').read_bytes()
        + (ROOT / 'filters' / 'diagram.lua').read_bytes()
        + (ROOT / 'vendor' / 'plantuml-version.txt').read_bytes()
    ).hexdigest()[:16]
    office['metadata']['diagram']['cache-dir'] = str(ROOT / '.cache' / 'diagrams' / signature)
    for name in ('office', 'pptx'):
        settings = dict(office)
        if name == 'pptx':
            settings['slide-level'] = 2
        (ROOT / 'config' / f'{name}.yaml').write_text(
            yaml.safe_dump(settings, allow_unicode=True, sort_keys=False), encoding='utf-8')
    # XLSX has its own settings file; existing Office defaults stay unchanged.
    (ROOT / 'config' / 'xlsx.yaml').write_text(
        yaml.safe_dump(office, allow_unicode=True, sort_keys=False), encoding='utf-8')
    command = [uv, 'run', '--no-project', '--no-config', '--offline', '--python',
               str(ROOT / '.venv' / 'Scripts' / 'python.exe'),
               'python', '-X', 'utf8', str(ROOT / 'server.py')]
    entry = {'command': command[0], 'args': command[1:],
             'env': {'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8'}}
    (ROOT / 'mcp-config.json').write_text(json.dumps(
        {'mcpServers': {'pandocx': entry}}, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return entry

if __name__ == '__main__':
    configure()
    print('Generated Office defaults and MCP configuration.')
