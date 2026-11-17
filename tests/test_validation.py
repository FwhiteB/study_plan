"""Regression tests for the structural validator. No network needed."""
import copy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


class ValidatorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / 'repo'
        shutil.copytree(ROOT, self.root, ignore=shutil.ignore_patterns('tests', '__pycache__'))
        self.course = self.root / 'courses/rl-demo'

    def tearDown(self):
        self.tmp.cleanup()

    def check(self):
        return subprocess.run(
            [sys.executable, str(self.root / 'scripts/validate.py')],
            cwd=self.root, capture_output=True, text=True)

    def edit(self, relative, modify):
        p = self.root / relative
        obj = yaml.safe_load(p.read_text(encoding='utf-8'))
        modify(obj)
        p.write_text(yaml.safe_dump(obj, allow_unicode=True, sort_keys=False), encoding='utf-8')

    def test_valid_demo(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_invalid_resume_pointer(self):
        self.edit('courses/rl-demo/lessons/L05/state.yaml',
                  lambda x: x['current'].update(step_id='S99'))
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('unknown unit/step', result.stdout)

    def test_invalid_plan_version(self):
        self.edit('courses/rl-demo/lessons/L05/state.yaml',
                  lambda x: x.update(plan_revision=99))
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('mismatches', result.stdout)

    def test_unstarted_lesson_does_not_need_generated_plan(self):
        self.edit('courses/rl-demo/course.yaml',
                  lambda x: x['lessons'].append({'id': 'L06', 'title': '未开始的示例课时',
                                                  'source_ids': [], 'status': 'not_started'}))
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_active_lesson_missing_plan_is_error(self):
        self.edit('courses/rl-demo/course.yaml',
                  lambda x: x['lessons'].append({'id': 'L06', 'title': '假设已在教学',
                                                  'source_ids': [], 'status': 'in_progress'}))
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('active lesson needs plan.yaml', result.stdout)

    def test_half_generated_plan_is_error(self):
        lesson_dir = self.course / 'lessons/L06'
        lesson_dir.mkdir(parents=True)
        (lesson_dir / 'plan.yaml').write_text('schema_version: "1.0"\n', encoding='utf-8')
        self.edit('courses/rl-demo/course.yaml',
                  lambda x: x['lessons'].append({'id': 'L06', 'title': '半生成',
                                                  'source_ids': [], 'status': 'not_started'}))
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('plan.yaml and state.yaml must both exist', result.stdout)

    def test_mastery_requires_evidence(self):
        self.edit('courses/rl-demo/student-progress.yaml',
                  lambda x: x['concepts'][0].update(mastery_level='applied'))
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('requires evidence', result.stdout)


if __name__ == '__main__':
    unittest.main()
