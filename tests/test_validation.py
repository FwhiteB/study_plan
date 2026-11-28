"""Regression tests for the structural validator. No network needed."""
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
        # Copy only fixtures. Real PDFs, editor caches and private courses stay out.
        for directory in ('scripts', 'tutor', 'docs'):
            shutil.copytree(ROOT / directory, self.root / directory,
                            ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(ROOT / 'tests/fixtures/courses/rl-demo', self.root / 'courses/rl-demo')
        self.course = self.root / 'courses/rl-demo'

    def tearDown(self):
        self.tmp.cleanup()

    def check(self):
        return subprocess.run(
            [sys.executable, str(self.root / 'scripts/validate.py'), 'rl-demo'],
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

    def test_inference_is_not_mastery_evidence(self):
        self.edit('courses/rl-demo/student-progress.yaml', lambda x: x['concepts'][0].update(
            mastery_level='applied', evidence=[{'type': 'inference', 'ref': 'guess',
                                                'summary': '模型猜测学生会做'}]))
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('requires evidence', result.stdout)

    def test_structured_observation_can_support_mastery(self):
        # Synthetic evidence is confined to the temporary fixture.
        self.edit('courses/rl-demo/student-progress.yaml', lambda x: x['concepts'][0].update(
            mastery_level='explained', evidence=[{'type': 'observation', 'ref': 'test/check-01',
                                                  'summary': '测试学生独立解释更新方向'}]))
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_changed_source_version_rejects_old_plan(self):
        self.edit('courses/rl-demo/course.yaml', lambda x: x['sources'].append(
            {'id': 'slides', 'kind': 'pdf_page', 'title': '测试', 'location': 'missing.pdf',
             'fingerprint': 'new-version', 'available': False, 'count': 2}))
        self.edit('courses/rl-demo/course.yaml', lambda x: x['lessons'][0].update(source_ids=['slides']))
        self.edit('courses/rl-demo/lessons/L05/plan.yaml',
                  lambda x: x.update(source_fingerprint={'slides': 'old-version'}))
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('source_fingerprint mismatch', result.stdout)

    def test_malformed_collections_report_errors_without_crash(self):
        for target, field in [('courses/rl-demo/course.yaml', 'sources'),
                              ('courses/rl-demo/lessons/L05/plan.yaml', 'units'),
                              ('courses/rl-demo/lessons/L05/state.yaml', 'return_stack')]:
            with self.subTest(field=field):
                self.edit(target, lambda x: x.update({field: None}))
                result = self.check()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('should be array', result.stdout)
                self.assertNotIn('Traceback', result.stderr)

    def test_unknown_review_status_rejected(self):
        self.edit('courses/rl-demo/review-queue.yaml', lambda x: x['items'].append(
            {'id': 'review-test', 'concept_id': 'td-error', 'reason': '测试', 'prompt_type': 'check',
             'status': 'unknown', 'due_at': None, 'evidence_refs': []}))
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('review.status', result.stdout)

    def test_student_active_lesson_also_needs_plan(self):
        self.edit('courses/rl-demo/course.yaml', lambda x: x['lessons'].append(
            {'id': 'L06', 'title': '测试', 'source_ids': [], 'status': 'planned'}))
        self.edit('courses/rl-demo/student-progress.yaml', lambda x: x['lessons'].append(
            {'id': 'L06', 'status': 'in_progress', 'completed_unit_ids': []}))
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('active lesson needs plan.yaml', result.stdout)

    def test_unknown_source_and_out_of_range_example_are_rejected(self):
        self.edit('courses/rl-demo/course.yaml', lambda x: x['sources'].append(
            {'id': 'slides', 'kind': 'pdf_page', 'title': '测试', 'location': 'missing.pdf',
             'fingerprint': None, 'available': False, 'count': 2}))
        for source_id, locator, expected in [('missing', 1, 'unknown source'),
                                              ('slides', 999, 'out of range'),
                                              ('slides', '2', 'must be integer')]:
            with self.subTest(source_id=source_id, locator=locator):
                self.edit('courses/rl-demo/lessons/L05/plan.yaml',
                          lambda x: x['units'][0]['examples'][0].update(source_refs=[
                              {'source_id': source_id, 'source_kind': 'pdf_page', 'locator': locator}]))
                result = self.check()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected, result.stdout)

    def test_invalid_return_point_rejected(self):
        self.edit('courses/rl-demo/lessons/L05/state.yaml', lambda x: x.update(
            mode='discussion', return_stack=[{'unit_id': 'U01', 'step_id': 'S99',
                                             'next_action': '恢复原来的动机讲解'}]))
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('invalid return_stack', result.stdout)


if __name__ == '__main__':
    unittest.main()
