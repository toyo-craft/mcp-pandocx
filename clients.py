"""Client adapters: merge only pandocx, back up, refuse replacement by default."""
import argparse
from datetime import datetime
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import tomlkit
from ruamel.yaml import YAML

NAMES = ('codex', 'opencode', 'hermes', 'claude-desktop', 'claude-code', 'cursor', 'vscode', 'copilot-cli')

def entry(root):
    shell = str(Path(os.environ.get('SystemRoot', 'C:/Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe')
    return {'command': shell, 'args': ['-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(root/'launch.ps1')]}

def formatted(name, base):
    if name == 'codex': return dict(base, startup_timeout_sec=60, tool_timeout_sec=300)
    if name == 'opencode':
        return {'type': 'local', 'command': [base['command'], *base['args']], 'timeout': {'startup': 60000, 'execution': 300000}}
    if name == 'hermes': return dict(base, enabled=True, timeout=300, connect_timeout=60)
    if name in ('claude-code', 'vscode'): return dict(base, type='stdio')
    if name == 'copilot-cli': return dict(base, type='local', tools=['*'])
    return dict(base)

def merge(path, branch, value, replace=False, kind='json'):
    original = path.read_bytes() if path.exists() else None
    source = original.decode('utf-8-sig') if original else ''
    yaml = YAML(); yaml.preserve_quotes = True
    if kind == 'toml': document = tomlkit.parse(source)
    elif kind == 'yaml': document = yaml.load(source) or {}
    else: document = json.loads(source) if source.strip() else {}
    node = document
    for key in branch: node = node.setdefault(key, {})
    old = node.get('pandocx')
    if old == value:
        print('Already registered:', path)
        return
    if old is not None and not replace:
        raise ValueError(f'{path}: pandocx already exists; use -ReplaceExisting to back up and replace it')
    node['pandocx'] = value
    if kind == 'toml': output = tomlkit.dumps(document)
    elif kind == 'yaml':
        stream = StringIO(); yaml.dump(document, stream); output = stream.getvalue()
    else: output = json.dumps(document, ensure_ascii=False, indent=2)+'\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    if (path.read_bytes() if path.exists() else None) != original:
        raise ValueError('Configuration changed during registration: ' + str(path))
    if original is not None:
        backup = path.with_name(path.name+'.before-pandocx-'+datetime.now().strftime('%Y%m%d%H%M%S%f')+'.bak')
        backup.write_bytes(original)
    temporary = path.with_name(path.name+'.pandocx.tmp')
    temporary.write_text(output, encoding='utf-8')
    temporary.replace(path)
    print('Registered:', path)

def register(name, root, home, appdata, hermes_home, replace):
    base = entry(root)
    mapping = {
        'codex': (home/'.codex/config.toml', ['mcp_servers'], 'toml'),
        'opencode': (home/'.config/opencode/opencode.json', ['mcp', 'servers'], 'json'),
        'hermes': (hermes_home/'config.yaml', ['mcp_servers'], 'yaml'),
        'claude-desktop': (appdata/'Claude/claude_desktop_config.json', ['mcpServers'], 'json'),
        'claude-code': (home/'.claude.json', ['mcpServers'], 'json'),
        'cursor': (home/'.cursor/mcp.json', ['mcpServers'], 'json'),
        'copilot-cli': (home/'.copilot/mcp-config.json', ['mcpServers'], 'json')
    }
    if name == 'vscode':
        code = shutil.which('code.cmd') or shutil.which('code')
        if not code: raise ValueError('VS Code CLI not found; use examples/vscode.json for manual registration')
        config = appdata/'Code/User/mcp.json'
        if config.exists():
            current = json.loads(config.read_text(encoding='utf-8-sig'))
            old = current.get('servers', {}).get('pandocx')
            if old and not replace and old != formatted(name, base):
                raise ValueError('VS Code pandocx already exists; use -ReplaceExisting')
            shutil.copy2(config, config.with_name(config.name+'.before-pandocx-'+datetime.now().strftime('%Y%m%d%H%M%S%f')+'.bak'))
        # Single-quoted PowerShell literals safely pass batch CLI arguments.
        quote = lambda value: "'" + value.replace("'", "''") + "'"
        command = '& ' + quote(code) + ' --add-mcp ' + quote(json.dumps(dict(formatted(name, base), name='pandocx')))
        subprocess.run([base['command'], '-NoProfile', '-Command', command], check=True)
        print('Registered through VS Code CLI (editor-managed MCP configuration).')
        return
    path, branch, kind = mapping[name]
    merge(path, branch, formatted(name, base), replace, kind)

def examples(root):
    folder = root/'examples'; folder.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        value = formatted(name, entry(root))
        if name == 'codex':
            doc = tomlkit.document(); doc['mcp_servers'] = {'pandocx': value}
            (folder/'codex.toml').write_text(tomlkit.dumps(doc), encoding='utf-8')
        elif name == 'hermes':
            yaml = YAML(); stream = StringIO(); yaml.dump({'mcp_servers': {'pandocx': value}}, stream)
            (folder/'hermes.yaml').write_text(stream.getvalue(), encoding='utf-8')
        else:
            doc = {'servers' if name == 'vscode' else 'mcpServers': {'pandocx': value}}
            if name == 'opencode': doc = {'mcp': {'servers': {'pandocx': value}}}
            (folder/(name+'.json')).write_text(json.dumps(doc, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('Client configuration examples:', folder)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--clients', default='')
    parser.add_argument('--replace-existing', action='store_true')
    parser.add_argument('--home', type=Path, default=Path.home())
    parser.add_argument('--appdata', type=Path, default=Path(os.environ.get('APPDATA', str(Path.home()/'AppData/Roaming'))))
    parser.add_argument('--hermes-home', type=Path)
    args = parser.parse_args()
    examples(args.root)
    failures = []
    for name in filter(None, map(str.strip, args.clients.split(','))):
        try:
            if name not in NAMES: raise ValueError('Unknown client: '+name)
            hermes = args.hermes_home or Path(os.environ.get('HERMES_HOME', str(args.home/'.hermes')))
            register(name, args.root, args.home, args.appdata, hermes, args.replace_existing)
        except Exception as exc:
            failures.append(name); print(f'Registration failed [{name}]: {exc}')
    if failures: raise SystemExit(1)

if __name__ == '__main__': main()
