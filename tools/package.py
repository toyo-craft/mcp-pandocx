"""Refresh Git-clone checksums or create a small optional release ZIP."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'.git', '__pycache__', '.venv', 'node_modules', 'browser-cache', 'dist', '.cache', '.uv-cache'}

def manifest():
    entries = {}
    if (ROOT/'.git').is_dir():
        result = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'],
                                cwd=ROOT, capture_output=True, check=True)
        paths = [ROOT/name for name in result.stdout.decode('utf-8').split('\0') if name]
    else:
        paths = list(ROOT.rglob('*'))
    for path in sorted(set(paths)):
        relative = path.relative_to(ROOT)
        if not path.is_file() or set(relative.parts) & SKIP or path.name == 'checksums.json': continue
        if path.suffix in ('.pyc', '.log', '.tmp', '.bak'): continue
        if path.name == '.env' or path.name.startswith('.env.'):
            raise RuntimeError('Do not distribute environment secrets: '+str(relative))
        if path.suffix.lower() in ('.jar', '.whl', '.exe', '.bundle'):
            raise RuntimeError('Do not commit dependency binaries: '+str(relative))
        with path.open('rb') as stream:
            entries[relative.as_posix()] = hashlib.file_digest(stream, 'sha256').hexdigest()
    (ROOT/'checksums.json').write_text(json.dumps(entries, indent=2)+'\n', encoding='utf-8', newline='\n')
    return entries

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--manifest-only', action='store_true')
    args = parser.parse_args(); entries = manifest()
    if args.manifest_only:
        print('Checksum manifest refreshed:', len(entries), 'files'); return
    version = json.loads((ROOT/'release-manifest.json').read_text(encoding='utf-8'))['version']
    output = ROOT/'dist'/f'mcp-pandocx-{version}-windows-x64.zip'
    output.parent.mkdir(exist_ok=True)
    with ZipFile(output, 'w', ZIP_DEFLATED, compresslevel=6) as archive:
        for name in [*entries, 'checksums.json']:
            archive.write(ROOT/name, 'mcp-pandocx-'+version+'/'+name)
    with output.open('rb') as stream: digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    output.with_suffix('.zip.sha256').write_text(digest+'  '+output.name+'\n', encoding='ascii')
    print(output.name, output.stat().st_size, digest)

if __name__ == '__main__': main()
