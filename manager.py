"""Versioned Windows deployment manager. Conversion code lives in payload/."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request
import uuid
from zipfile import ZipFile

PACKAGE = Path(__file__).resolve().parent
VERSION = '1.2.0'

def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    temp.replace(path)

def load(path, default=None):
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else default

def run(args, env=None, log=None):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True,
                            encoding='utf-8', errors='replace', env=env,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if log:
        with log.open('a', encoding='utf-8') as stream:
            stream.write('\n$ ' + str(args[0]) + '\n' + result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(f'{Path(str(args[0])).name} failed ({result.returncode}); ' +
                           (f'see {log}' if log else (result.stderr or result.stdout)[-2500:]))
    return result.stdout.strip()

def tool(name):
    value = shutil.which(name)
    if not value: raise RuntimeError('Required tool not found on PATH: ' + name)
    return value

def verify_package():
    entries = load(PACKAGE/'checksums.json')
    if not entries: raise RuntimeError('Distribution checksums.json is missing')
    for relative, digest in entries.items():
        path = (PACKAGE/relative).resolve()
        if not path.is_relative_to(PACKAGE.resolve()) or not path.is_file():
            raise RuntimeError('Missing/invalid package file: ' + relative)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError('Package checksum mismatch: ' + relative)

def release(root, name):
    if not name or not re.fullmatch(r'[A-Za-z0-9._-]+', name):
        raise RuntimeError('Invalid release identifier')
    path = (root/'releases'/name).resolve()
    if not path.is_relative_to((root/'releases').resolve()):
        raise RuntimeError('Release path is outside installation')
    return path

def state(root): return load(root/'state.json', {'active': None, 'previous': None, 'history': []})

def activate(root, identifier):
    path = release(root, identifier)
    info = load(path/'release.json', {})
    if info.get('status') != 'passed' or not (path/'.venv/Scripts/python.exe').is_file():
        raise RuntimeError('Only a successfully tested release can be activated')
    current = state(root)
    if current['active'] == identifier: return
    current['previous'], current['active'] = current['active'], identifier
    current['history'].append({'active': identifier, 'time': dt.datetime.now(dt.timezone.utc).isoformat()})
    write_json(root/'state.json', current)
    print('Active release:', identifier, flush=True)

def get_json(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'mcp-pandocx/1.2.0'})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)

def download(url, path):
    request = urllib.request.Request(url, headers={'User-Agent': 'mcp-pandocx/1.2.0'})
    with urllib.request.urlopen(request, timeout=120) as response, path.open('wb') as output:
        shutil.copyfileobj(response, output)

def file_sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def validated_jar(candidate, root):
    specification = load(PACKAGE/'validated-downloads.json')['plantuml']
    cached = root/'cache/downloads'/('plantuml-'+specification['version']+'.jar')
    cached.parent.mkdir(parents=True, exist_ok=True)
    expected = specification['sha256']
    if not cached.exists() or file_sha256(cached) != expected:
        temporary = cached.with_name(cached.name+'.'+uuid.uuid4().hex+'.tmp')
        try:
            download(specification['url'], temporary)
            if file_sha256(temporary) != expected:
                raise RuntimeError('Validated PlantUML download checksum mismatch')
            temporary.replace(cached)
        finally:
            temporary.unlink(missing_ok=True)
    shutil.copy2(cached, candidate/'vendor/plantuml.jar')
    (candidate/'vendor/plantuml-version.txt').write_text(specification['version'], encoding='utf-8')

def install_mermaid(candidate, node, env, log, latest=False):
    npm = Path(tool('npm.cmd'))
    npm_cli = next((p for p in (npm.parent/'node_modules/npm/bin/npm-cli.js',
                                Path(node).parent/'node_modules/npm/bin/npm-cli.js') if p.is_file()), None)
    if npm_cli is None: raise RuntimeError('Cannot locate npm-cli.js next to Node.js/npm')
    arguments = (['install', '--save-exact', '@mermaid-js/mermaid-cli@latest'] if latest else ['ci'])
    run([node, npm_cli, *arguments, '--prefix', candidate, '--ignore-scripts'], env, log)
    browser_installer = candidate/'node_modules/puppeteer/install.mjs'
    if not browser_installer.is_file():
        raise RuntimeError('Puppeteer browser installer needs a compatibility review')
    run([node, browser_installer], env, log)

def save_package(root):
    if PACKAGE != (root/'package').resolve():
        shutil.copytree(PACKAGE, root/'package', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('__pycache__', '.git', 'dist', '.venv',
                                                     'node_modules', '.cache', '.uv-cache'))

def extract(bundle, destination):
    with ZipFile(bundle) as archive:
        for name in archive.namelist():
            if not (destination/name).resolve().is_relative_to(destination.resolve()):
                raise RuntimeError('Invalid archive path: ' + name)
        # Python's standard extraction needs an extended Windows path when
        # a custom install root plus dependency filenames exceeds MAX_PATH.
        target = str(destination.resolve())
        if os.name == 'nt' and not target.startswith('\\\\?\\'):
            target = '\\\\?\\' + target
        archive.extractall(target)

def update_diagram(candidate):
    commit = get_json('https://api.github.com/repos/pandoc-ext/diagram/commits/main')['sha']
    target = candidate/'filters/diagram.lua'
    download(f'https://raw.githubusercontent.com/pandoc-ext/diagram/{commit}/_extensions/diagram/diagram.lua', target)
    source = target.read_text(encoding='utf-8')
    # Apply only the compatibility changes already tested in this distribution.
    original = (PACKAGE/'payload/vendor/diagram-upstream.lua').read_text(encoding='utf-8')
    patched = (PACKAGE/'payload/filters/diagram.lua').read_text(encoding='utf-8')
    for name in ('read_file', 'write_file'):
        pattern = rf'local function {name} .*?^end'
        before = re.search(pattern, original, re.M | re.S).group()
        after = re.search(pattern, patched, re.M | re.S).group()
        if source.count(before) != 1:
            raise RuntimeError('Latest diagram filter needs a compatibility review; validated version remains available')
        source = source.replace(before, after, 1)
    source = source.replace('{"--pdfFit", "--input", infile, "--output", outfile}',
                            '{"--input", infile, "--output", outfile}')
    target.write_text(source, encoding='utf-8')
    return commit

def install(root, mode, offline=False):
    verify_package()
    if len(str(root).encode('utf-16-le')) // 2 > 110:
        raise RuntimeError('Choose an installation path of at most 110 UTF-16 characters (browser executable path limit)')
    if offline: raise RuntimeError('This online distribution requires downloads; use the bundled distribution for offline installation')
    uv, node, java = tool('uv'), tool('node'), tool('java')
    node_version = run([node, '--version'])
    if int(node_version.lstrip('v').split('.')[0]) < 22:
        raise RuntimeError('Node.js 22 or later is required')
    java_result = subprocess.run([java, '-version'], capture_output=True, text=True)
    java_version = java_result.stderr + java_result.stdout
    match = re.search(r'version "(\d+)', java_version)
    if java_result.returncode or not match or int(match.group(1)) < 21:
        raise RuntimeError('Java 21 or later is required')
    identifier = f'{VERSION}-' + ('v' if mode == 'validated' else 'l') + '-' + dt.datetime.now().strftime('%y%m%d%H%M%S') + '-' + uuid.uuid4().hex[:4]
    candidate = release(root, identifier)
    shutil.copytree(PACKAGE/'payload', candidate)
    log = candidate/'installation.log'
    info = {'id': identifier, 'distribution_version': VERSION, 'mode': mode, 'status': 'installing',
            'host': {'node': node_version, 'java': java_version.strip()}, 'environment': {}}
    write_json(candidate/'release.json', info)
    env = os.environ.copy()
    env.update(PYTHONUTF8='1', PYTHONIOENCODING='utf-8', PUPPETEER_CACHE_DIR=str(candidate/'browser-cache'))
    env.pop('PYPANDOC_PANDOC', None)
    uv_args = [uv, '--cache-dir', root/'cache/uv'] + (['--offline'] if offline else [])
    python = candidate/'.venv/Scripts/python.exe'
    try:
        print('Creating isolated release:', identifier, flush=True)
        run([*uv_args, 'venv', '--python', '3.13', candidate/'.venv'], env, log)
        if mode == 'validated':
            print('Downloading pinned validated packages and browser...', flush=True)
            run([*uv_args, 'pip', 'install', '--python', python,
                 '-r', candidate/'requirements.lock'], env, log)
            install_mermaid(candidate, node, env, log)
            validated_jar(candidate, root)
            pandoc = candidate/'.venv/Lib/site-packages/pypandoc/files/pandoc.exe'
        else:
            print('Resolving latest Python, Pandoc, PlantUML, Mermaid and diagram versions...', flush=True)
            run([*uv_args, 'pip', 'install', '--python', python, '--upgrade',
                 'mcp-pandoc', 'pypandoc-binary', 'resvg-py', 'lxml', 'XlsxWriter', 'tomlkit', 'ruamel.yaml'], env, log)
            install_mermaid(candidate, node, env, log, latest=True)
            plantuml = get_json('https://api.github.com/repos/plantuml/plantuml/releases/latest')
            asset = next(a for a in plantuml['assets'] if a['name'] == 'plantuml.jar')
            download(asset['browser_download_url'], candidate/'vendor/plantuml.jar')
            (candidate/'vendor/plantuml-version.txt').write_text(plantuml['tag_name'], encoding='utf-8')
            info['diagram_commit'] = update_diagram(candidate)
            upstream = get_json('https://api.github.com/repos/jgm/pandoc/releases/latest')
            asset = next(a for a in upstream['assets'] if re.search(r'windows-x86_64\.zip$', a['name']))
            bundle = candidate/'pandoc-download.zip'
            download(asset['browser_download_url'], bundle)
            pandoc = candidate/'tools/pandoc.exe'
            pandoc.parent.mkdir()
            with ZipFile(bundle) as archive:
                entry = next(n for n in archive.namelist() if n.endswith('/pandoc.exe') or n == 'pandoc.exe')
                pandoc.write_bytes(archive.read(entry))
            bundle.unlink()
        env['PYPANDOC_PANDOC'] = str(pandoc)
        run([python, '-X', 'utf8', candidate/'configure.py'], env, log)
        entry_path = candidate/'mcp-config.json'
        entry = load(entry_path)
        entry['mcpServers']['pandocx']['env'].update({
            'PUPPETEER_CACHE_DIR': env['PUPPETEER_CACHE_DIR'], 'PYPANDOC_PANDOC': str(pandoc)})
        write_json(entry_path, entry)
        print('Testing DOCX, PPTX, XLSX and every diagram notation...', flush=True)
        run([python, '-X', 'utf8', candidate/'tests/create_templates.py'], env, log)
        for test in ('test_mcp.py', 'test_xlsx.py'):
            run([python, '-X', 'utf8', candidate/'tests'/test], env, log)
        info['packages'] = run([*uv_args, 'pip', 'freeze', '--python', python], env, log).splitlines()
        info['pandoc_version'] = run([pandoc, '--version']).splitlines()[0]
        info['mermaid_version'] = load(candidate/'node_modules/@mermaid-js/mermaid-cli/package.json')['version']
        info['plantuml_version'] = (candidate/'vendor/plantuml-version.txt').read_text(encoding='utf-8-sig').strip()
        info['artifact_sha256'] = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in {
            'pandoc': pandoc, 'plantuml': candidate/'vendor/plantuml.jar',
            'diagram': candidate/'filters/diagram.lua'}.items()}
        info['environment'] = {key: env[key] for key in ('PYTHONUTF8', 'PYTHONIOENCODING', 'PUPPETEER_CACHE_DIR', 'PYPANDOC_PANDOC')}
        info.update(status='passed', tested_at=dt.datetime.now(dt.timezone.utc).isoformat(), office_visual_inspection='not verified')
        write_json(candidate/'release.json', info)
        # Save an independent package for subsequent updates and reinstalling validated mode.
        save_package(root)
        for name in ('manage.ps1', 'launch.ps1'):
            temporary = root/(name+'.tmp')
            temporary.write_bytes((PACKAGE/name).read_bytes())
            temporary.replace(root/name)
        activate(root, identifier)
        print('Installation and conversion tests passed.', flush=True)
        return candidate
    except Exception as exc:
        info.update(status='failed', error=str(exc))
        write_json(candidate/'release.json', info)
        raise

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['install', 'update', 'list', 'use', 'rollback', 'register', 'examples', 'doctor'])
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--mode', choices=['validated', 'latest'])
    parser.add_argument('--version')
    parser.add_argument('--clients', default='')
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--non-interactive', action='store_true')
    parser.add_argument('--fallback', choices=['ask', 'validated', 'stop'], default='ask')
    parser.add_argument('--replace-existing', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    # Prevent concurrent install/update/switch operations.
    import msvcrt
    with (root/'manager.lock').open('a+b') as lock:
        lock.seek(0); lock.write(b'0'); lock.flush(); lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        if args.action in ('install', 'update'):
            mode = args.mode or ('validated' if args.non_interactive else
                                ('latest' if input('1: validated (recommended), 2: latest [1]: ').strip() == '2' else 'validated'))
            try: install(root, mode, args.offline)
            except Exception as exc:
                print('Candidate failed; active release was not changed. ' + str(exc), flush=True)
                fallback = args.fallback == 'validated'
                if mode == 'latest' and args.fallback == 'ask' and not args.non_interactive:
                    fallback = input('Download validated versions instead? [y/N]: ').lower() == 'y'
                if mode != 'latest' or not fallback: raise
                install(root, 'validated', args.offline)
            if args.action == 'install' and not args.non_interactive and not args.clients:
                print('Clients: codex,opencode,hermes,claude-desktop,claude-code,cursor,vscode,copilot-cli')
                args.clients = input('Register clients (comma-separated, Enter to skip): ').strip()
        elif args.action == 'use':
            selected = args.version
            if selected == 'validated':
                options = sorted(p for p in (root/'releases').glob('*/release.json')
                                 if load(p).get('mode') == 'validated' and load(p).get('status') == 'passed')
                if not options: raise RuntimeError('No validated environment installed; run update --mode validated first')
                selected = options[-1].parent.name
            activate(root, selected)
        elif args.action == 'rollback': activate(root, state(root)['previous'])
        elif args.action == 'list':
            print(json.dumps(state(root), ensure_ascii=False, indent=2))
            for path in sorted((root/'releases').glob('*/release.json')):
                info = load(path)
                print(info['id'], info['status'], info.get('pandoc_version', ''), 'Mermaid', info.get('mermaid_version', ''))
        elif args.action == 'doctor':
            for name in ('uv', 'node', 'java'): print(name, tool(name))
            print('Install root:', root)
            print('Active release:', state(root)['active'])
        if args.action in ('register', 'examples') or args.clients:
            active = release(root, state(root)['active'])
            command = [active/'.venv/Scripts/python.exe', '-X', 'utf8', PACKAGE/'clients.py', '--root', root]
            if args.action != 'examples': command += ['--clients', args.clients]
            if args.replace_existing: command += ['--replace-existing']
            print(run(command), flush=True)

if __name__ == '__main__':
    try: main()
    except Exception as exc:
        print('ERROR:', exc, file=sys.stderr)
        sys.exit(1)
