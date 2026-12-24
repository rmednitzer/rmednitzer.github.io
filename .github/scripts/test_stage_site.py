#!/usr/bin/env python3
"""Offline tests for publication boundaries and the deployable site's own links."""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from stage_site import ROOT, public_paths, stage, verify


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='site-publication-test-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'source'
        self.root.mkdir()
        for name in (*public_paths(ROOT), '.github/pages-files.txt'):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        self.output = Path(self.tmp.name) / 'public'

    def append_manifest(self, name):
        path = self.root / '.github/pages-files.txt'
        path.write_text(path.read_text(encoding='utf-8') + name + '\n', encoding='utf-8')

    def test_complete_public_site_without_repository_files(self):
        for name in ('CHANGELOG.md', 'AGENTS.md', 'audit/private.md', '.env'):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('Synthetic excluded fixture')
        self.append_manifest('')
        stage(self.root, self.output)
        self.assertEqual(set(public_paths(self.root)),
                         {p.relative_to(self.output).as_posix()
                          for p in self.output.rglob('*') if p.is_file()})
        for name in ('CHANGELOG.md', 'AGENTS.md', 'audit/private.md', '.env'):
            self.assertFalse((self.output / name).exists())
        # Existing validators run against the packaged site, not the repository.
        for script in ('check_links.py', 'check_csp_hashes.py', 'check_asset_versions.py'):
            subprocess.run([sys.executable, str(ROOT / '.github/scripts' / script)],
                           cwd=self.output, check=True, capture_output=True, text=True)
        spec = importlib.util.spec_from_file_location('profile_check',
                     ROOT / '.github/scripts/check_profile.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.validate(self.output), [])

    def test_unknown_file_and_modified_file_rejected(self):
        stage(self.root, self.output)
        extra = self.output / 'unexpected.txt'
        extra.write_text('synthetic')
        with self.assertRaises(ValueError): verify(self.root, self.output)
        extra.unlink()
        (self.output / 'index.html').write_text('modified')
        with self.assertRaises(ValueError): verify(self.root, self.output)

    def test_missing_required_file(self):
        (self.root / 'index.html').unlink()
        with self.assertRaises(OSError): stage(self.root, self.output)
        self.assertFalse(self.output.exists())

    def test_required_file_must_be_listed(self):
        path = self.root / '.github/pages-files.txt'
        path.write_text(path.read_text(encoding='utf-8').replace('.well-known/security.txt\n', ''), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, r"Required public files missing: \['.well-known/security.txt'\]"):
            stage(self.root, self.output)

    def test_size_budget(self):
        with patch('stage_site.MAX_FILE_BYTES', 1000), self.assertRaisesRegex(ValueError, 'exceeds size budget'):
            stage(self.root, self.output)

    def test_destination_that_only_resolves_to_the_source(self):
        for path in (self.root / 'missing' / '..', self.root / 'missing' / '..' / '..'):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'cannot replace the source or an ancestor'):
                stage(self.root, path)

    def test_manifest_traversal_glob_and_repository_paths(self):
        original = (self.root / '.github/pages-files.txt').read_text(encoding='utf-8')
        for reason, names in (
                ('Invalid public path', ('.', './index.html', '../private.txt', '/etc/passwd', 'fonts/*.woff2')),
                ('Duplicate public path', ('index.html',)),
                ('Repository-only path', ('NOTES.md', 'renovate.json5','.github/policy.txt', '.git/config',
                                          '.forgejo/x.yml', '.claude/settings.json', 'audit/report.txt', 'docs/x.svg'))):
            for name in names:
                with self.subTest(name=name):
                    (self.root / '.github/pages-files.txt').write_text(original, encoding='utf-8')
                    self.append_manifest(name)
                    with self.assertRaisesRegex(ValueError, reason): stage(self.root, self.output)
                    self.assertFalse(self.output.exists())

    def test_page_without_validation_is_refused(self):
        (self.root / 'draft.html').write_text('<!DOCTYPE html><title>Synthetic</title>')
        self.append_manifest('draft.html')
        with self.assertRaisesRegex(ValueError, 'not covered by the validators'):
            stage(self.root, self.output)

    def test_source_symlink(self):
        path = self.root / 'index.md'
        path.unlink()
        path.symlink_to(self.root / 'index.html')
        with self.assertRaises(ValueError): stage(self.root, self.output)

    def test_source_hardlink(self):
        path = self.root / 'index.md'
        path.unlink()
        os.link(self.root / 'index.html', path)
        with self.assertRaises(ValueError): stage(self.root, self.output)

    def test_parent_symlink(self):
        fonts = self.root / 'fonts'
        fonts.rename(self.root / 'fonts-original')
        fonts.symlink_to(self.root / 'fonts-original', target_is_directory=True)
        with self.assertRaises(ValueError): stage(self.root, self.output)

    def test_artifact_symlink(self):
        stage(self.root, self.output)
        path = self.output / 'index.md'
        path.unlink()
        path.symlink_to(self.root / 'index.md')
        with self.assertRaises(ValueError): verify(self.root, self.output)

    def test_artifact_hardlink(self):
        stage(self.root, self.output)
        os.link(self.output / 'index.md', Path(self.tmp.name) / 'second-name')
        with self.assertRaisesRegex(ValueError, 'special or linked file'): verify(self.root, self.output)

    def test_artifact_must_be_a_directory_itself(self):
        stage(self.root, self.output)
        link = Path(self.tmp.name) / 'link'
        link.symlink_to(self.output, target_is_directory=True)
        for path in (link, self.output / 'index.md', self.output / 'missing'):
            with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, 'not a regular directory'):
                verify(self.root, path)

    def test_existing_output_not_overwritten(self):
        self.output.mkdir()
        marker = self.output / 'keep.txt'
        marker.write_text('preserved')
        with self.assertRaises(ValueError): stage(self.root, self.output)
        self.assertEqual(marker.read_text(), 'preserved')
        link = Path(self.tmp.name) / 'dangling'
        link.symlink_to(Path(self.tmp.name) / 'missing')
        with self.assertRaisesRegex(ValueError, 'already exists'): stage(self.root, link)


if __name__ == '__main__':
    unittest.main()
