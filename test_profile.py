import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from xml.etree import ElementTree
import generate


class ProfileTest(unittest.TestCase):
    def test_minimal_profile(self):
        repo = dict(description="Music player", language="Rust", fork=False,
                    stargazers_count=3, forks_count=0)
        with tempfile.TemporaryDirectory() as tmp, patch.object(generate, "ART", Path(tmp)):
            for mobile, layout, stars in [(False, "wide", 3), (True, "compact", 2)]:
                generate.cursor[390 if mobile else 846] = (0, 0)
                generate.hero(mobile, 1, "sample")
                generate.card("2026-12-30", "Music", repo, mobile)
                card = (Path(tmp) / f"repo-stellar-{layout}-Music.svg").read_text()
                self.assertEqual(card.count('class="spark"'), stars)
                self.assertNotIn("<filter", card)
                self.assertIn('class="wave"', card)
                hero = (Path(tmp) / ("hero-stellar-mobile.svg" if mobile else "hero-stellar.svg")).read_text()
                self.assertIn(generate.PAD, hero)
                self.assertIn(generate.sprite(generate.PLANET), hero)
                self.assertIn('class="jet"', hero)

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
            self.assertTrue(Path('assets/repo-stellar-wide-First.svg').exists())
            self.assertIn('assets/repo-stellar-compact-First.svg', readme.read_text())
            self.assertIn('href="CERTIFICATIONS.md"', readme.read_text())
            before = {f: f.read_bytes() for f in Path("assets").glob("*.svg")}
            generate.render(*generate.collect())
            self.assertEqual(before, {f: f.read_bytes() for f in Path("assets").glob("*.svg")})
            projects.remove('First')
            projects.append('Empty')
            data.clear()
            data['Rust'] = 30
            generate.render(*generate.collect())
            sky = Path("assets/hero-stellar.svg")
            self.assertNotEqual(before[sky], sky.read_bytes())
            self.assertIn('Empty', readme.read_text())
            self.assertIn('Rust', readme.read_text())
            self.assertNotIn('Python', readme.read_text())
            self.assertFalse(Path('assets/repo-stellar-wide-First.svg').exists())
            for file in Path('assets').glob('*.svg'):
                ElementTree.parse(file)
