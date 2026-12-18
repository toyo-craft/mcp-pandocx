"""No real client settings are touched: all adapter tests use temporary homes."""
from pathlib import Path
import json
import hashlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manager
import clients

class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='pandoc-dist-test-')
        self.root = Path(self.temp.name)
    def tearDown(self): self.temp.cleanup()

    def candidate(self, name, mode='validated', status='passed'):
        path = self.root/'releases'/name
        (path/'.venv/Scripts').mkdir(parents=True)
        (path/'.venv/Scripts/python.exe').touch()
        manager.write_json(path/'release.json', {'id': name, 'mode': mode, 'status': status})

    def test_switch_downgrade_and_rollback(self):
        self.candidate('a'); self.candidate('b', 'latest'); self.candidate('bad', status='failed')
        manager.activate(self.root, 'a'); manager.activate(self.root, 'b')
        manager.activate(self.root, 'a')
        self.assertEqual(manager.state(self.root)['previous'], 'b')
        manager.activate(self.root, manager.state(self.root)['previous'])
        self.assertEqual(manager.state(self.root)['active'], 'b')
        with self.assertRaises(RuntimeError): manager.activate(self.root, 'bad')
        self.assertEqual(manager.state(self.root)['active'], 'b')
        with self.assertRaises(RuntimeError): manager.release(self.root, '../escape')

    def test_client_adapters_preserve_other_settings(self):
        home, appdata, hermes = self.root/'home', self.root/'appdata', self.root/'hermes'
        for name in clients.NAMES:
            if name == 'vscode': continue
            clients.register(name, self.root, home, appdata, hermes, False)
            clients.register(name, self.root, home, appdata, hermes, False)
        path = home/'.cursor/mcp.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        data['untouched'] = {'value': '日本語'}
        data['mcpServers']['other'] = {'command': 'other.exe'}
        data['mcpServers']['pandocx'] = {'command': 'old.exe'}
        path.write_text(json.dumps(data), encoding='utf-8')
        original = path.read_bytes()
        with self.assertRaises(ValueError): clients.register('cursor', self.root, home, appdata, hermes, False)
        self.assertEqual(path.read_bytes(), original)
        clients.register('cursor', self.root, home, appdata, hermes, True)
        final = json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual(final['untouched'], data['untouched'])
        self.assertEqual(final['mcpServers']['other'], {'command': 'other.exe'})
        self.assertTrue(any(p.read_bytes() == original for p in path.parent.glob('*.bak')))

    def test_fallback_choice(self):
        calls = []
        def install(root, mode, offline=False):
            calls.append(mode)
            if mode == 'latest': raise RuntimeError('simulated incompatible candidate')
        argv = ['manager.py', 'install', '--root', str(self.root), '--mode', 'latest',
                '--non-interactive', '--fallback', 'validated']
        with patch.object(sys, 'argv', argv), patch.object(manager, 'install', install): manager.main()
        self.assertEqual(calls, ['latest', 'validated'])
        calls.clear()
        argv[-1] = 'stop'
        with patch.object(sys, 'argv', argv), patch.object(manager, 'install', install):
            with self.assertRaises(RuntimeError): manager.main()
        self.assertEqual(calls, ['latest'])

    def test_manual_examples(self):
        clients.examples(self.root)
        self.assertEqual(len(list((self.root/'examples').iterdir())), len(clients.NAMES))
        doc = json.loads((self.root/'examples/vscode.json').read_text(encoding='utf-8'))
        self.assertEqual(doc['servers']['pandocx']['type'], 'stdio')

    def test_pandocx_coexists_with_pandoc(self):
        home, appdata, hermes = self.root/'home', self.root/'appdata', self.root/'hermes'
        path = home/'.cursor/mcp.json'; path.parent.mkdir(parents=True)
        official = {'command': 'uvx', 'args': ['mcp-pandoc']}
        path.write_text(json.dumps({'mcpServers': {'pandoc': official}}), encoding='utf-8')
        clients.register('cursor', self.root, home, appdata, hermes, False)
        servers = json.loads(path.read_text(encoding='utf-8'))['mcpServers']
        self.assertEqual(servers['pandoc'], official)
        self.assertIn('pandocx', servers)

    def test_deployment_does_not_copy_git_metadata(self):
        package = self.root/'source'; package.mkdir()
        (package/'.git').mkdir(); (package/'.git/config').write_text('not-for-deployment')
        (package/'dist').mkdir(); (package/'dist/test.zip').write_bytes(b'archive')
        (package/'manager.py').write_text('source')
        target = self.root/'installation'
        with patch.object(manager, 'PACKAGE', package): manager.save_package(target)
        self.assertTrue((target/'package/manager.py').is_file())
        self.assertFalse((target/'package/.git').exists())
        self.assertFalse((target/'package/dist').exists())

    def test_validated_download_cache_and_hash(self):
        package, candidate = self.root/'package', self.root/'candidate'
        package.mkdir(); (candidate/'vendor').mkdir(parents=True)
        data = b'validated-test-jar'
        manager.write_json(package/'validated-downloads.json', {'plantuml': {
            'version': 'v-test', 'url': 'https://example.invalid/plantuml.jar',
            'sha256': hashlib.sha256(data).hexdigest()}})
        def download(url, path): path.write_bytes(data)
        with patch.object(manager, 'PACKAGE', package), patch.object(manager, 'download', side_effect=download) as fetch:
            manager.validated_jar(candidate, self.root)
            manager.validated_jar(candidate, self.root)
            self.assertEqual(fetch.call_count, 1)
            (self.root/'cache/downloads/plantuml-v-test.jar').write_bytes(b'corrupt')
            manager.validated_jar(candidate, self.root)
            self.assertEqual(fetch.call_count, 2)
        self.assertEqual((candidate/'vendor/plantuml.jar').read_bytes(), data)

    def test_validated_bad_hash_is_rejected(self):
        package, candidate = self.root/'package', self.root/'candidate'
        package.mkdir(); (candidate/'vendor').mkdir(parents=True)
        manager.write_json(package/'validated-downloads.json', {'plantuml': {
            'version': 'v-test', 'url': 'https://example.invalid/plantuml.jar', 'sha256': '0'*64}})
        with patch.object(manager, 'PACKAGE', package), patch.object(manager, 'download', side_effect=lambda url,path: path.write_bytes(b'wrong')):
            with self.assertRaisesRegex(RuntimeError, 'checksum mismatch'):
                manager.validated_jar(candidate, self.root)
        self.assertFalse((candidate/'vendor/plantuml.jar').exists())
        self.assertFalse(list((self.root/'cache/downloads').glob('*.tmp')))

    def test_mermaid_locked_or_latest(self):
        npm = self.root/'node/npm.cmd'
        cli = npm.parent/'node_modules/npm/bin/npm-cli.js'
        cli.parent.mkdir(parents=True); cli.touch(); npm.touch()
        candidate = self.root/'candidate'
        installer = candidate/'node_modules/puppeteer/install.mjs'
        installer.parent.mkdir(parents=True); installer.touch()
        with patch.object(manager, 'tool', return_value=str(npm)), patch.object(manager, 'run') as execute:
            manager.install_mermaid(candidate, 'node.exe', {}, None)
            first = list(map(str,execute.call_args_list[0].args[0]))
            self.assertIn('ci', first)
            self.assertNotIn('@mermaid-js/mermaid-cli@latest', first)
            self.assertIn(str(installer), list(map(str,execute.call_args_list[1].args[0])))
            execute.reset_mock()
            manager.install_mermaid(candidate, 'node.exe', {}, None, latest=True)
            self.assertIn('@mermaid-js/mermaid-cli@latest', execute.call_args_list[0].args[0])

if __name__ == '__main__': unittest.main()
