import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from xml.etree import ElementTree
import generate


class ProfileTest(unittest.TestCase):
    def test_refresh(self):
        projects = ['radiantfalcon', 'First', 'Blocked', 'Fork']
        data = {'Python': 400, 'NSIS': 50}

        def api(path):
            if path.startswith('users/'):
                return [dict(name=name, private=False, fork=name=='Fork',
                             description='A & B <test>', language=None,
                             stargazers_count=3, forks_count=2) for name in projects]
            if 'Blocked' in path or 'Empty' in path and 'commits' in path:
                raise HTTPError(path, 451 if 'Blocked' in path else 409, '', {}, None)
            if path.endswith('languages'):
                return {'Java': 10} if 'Fork' in path else data
            return [{'commit': {'committer': {'date':'2026-01-02T03:04:05Z'}}}]

        with tempfile.TemporaryDirectory() as tmp, patch.object(generate, 'get', api):
            self.addCleanup(os.chdir, os.getcwd())
            os.chdir(tmp)
            generate.render(*generate.collect())
            readme = Path('README.md')
            self.assertIn('Python', readme.read_text())
            self.assertNotIn('Blocked', readme.read_text())
            self.assertNotIn('Java', readme.read_text())
            self.assertNotIn('NSIS', readme.read_text())
            self.assertTrue(Path('assets/repo-wide-First.svg').exists())
            self.assertIn('assets/repo-compact-First.svg', readme.read_text())
            self.assertIn('href="CERTIFICATIONS.md"', readme.read_text())
            projects.remove('First')
            projects.append('Empty')
            data.clear()
            data['Rust'] = 30
            generate.render(*generate.collect())
            self.assertIn('Empty', readme.read_text())
            self.assertIn('Rust', readme.read_text())
            self.assertNotIn('Python', readme.read_text())
            self.assertFalse(Path('assets/repo-wide-First.svg').exists())
            for file in Path('assets').glob('*.svg'):
                ElementTree.parse(file)

    def test_shuffle(self):
        for i in range(100):
            moves = generate.shuffle([('', str(i), {})])
            self.assertEqual(len(moves[0]), 7)
            for step in zip(*moves):
                self.assertEqual(sorted(step), [0, 1, 2])
            for before, after in zip(list(zip(*moves)), list(zip(*moves))[1:]):
                self.assertEqual(sum(a != b for a,b in zip(before,after)), 2)
