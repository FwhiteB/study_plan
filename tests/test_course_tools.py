"""Exercise a complete local lifecycle on isolated fixtures; no model or network."""
import copy
import hashlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import course as course_tools
from validate import fingerprint, read_yaml, validate_course


class CourseToolsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for directory in ('tutor', 'docs'):
            shutil.copytree(ROOT / directory, self.root / directory)
        shutil.copytree(ROOT / 'tests/fixtures/courses/rl-demo', self.root / 'courses/rl-demo')
        self.state_path = self.root / 'courses/rl-demo/lessons/L05/state.yaml'

    def test_initialize_empty_course_and_refuse_overwrite(self):
        base = course_tools.initialize(self.root, 'new-course', '测试课程')
        self.assertEqual(validate_course('new-course', self.root)[0], [])
        before = (base / 'student-progress.yaml').read_bytes()
        with self.assertRaises(FileExistsError):
            course_tools.initialize(self.root, 'new-course', '不可覆盖')
        self.assertEqual((base / 'student-progress.yaml').read_bytes(), before)
        self.assertFalse((base / 'lessons').exists())

    def test_invalid_id_cannot_escape_courses(self):
        with self.assertRaises(ValueError):
            course_tools.initialize(self.root, '../escape', '测试')

    def test_discuss_save_and_resume_in_separate_cli_process(self):
        original = read_yaml(self.state_path)
        candidate = copy.deepcopy(original)
        candidate.update(mode='discussion', pending_checkpoint='check-02',
                         return_stack=[{'unit_id': 'U01', 'step_id': 'S01',
                                        'next_action': '恢复 U01 的动机讲解'}],
                         next_action='先回答关于更新稳定性的插问，再返回 U01/S01。')
        digest = hashlib.sha256(self.state_path.read_bytes()).hexdigest()
        result = course_tools.save_state(self.root, 'rl-demo', 'L05', candidate, 0, digest)
        self.assertEqual(result['revision'], 1)
        # Run the CLI in a fresh process, which cannot rely on this process's memory.
        import subprocess
        shutil.copytree(ROOT / 'scripts', self.root / 'scripts',
                        ignore=shutil.ignore_patterns('__pycache__'))
        process = subprocess.run([sys.executable, str(self.root / 'scripts/course.py'),
                                  'resume', 'rl-demo', 'L05'], capture_output=True, text=True)
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        resumed = yaml.safe_load(process.stdout)
        self.assertEqual(resumed['return_stack'][0]['step_id'], 'S01')
        self.assertEqual(resumed['pending_checkpoint'], 'check-02')
        candidate = read_yaml(self.state_path)
        point = candidate['return_stack'].pop()
        candidate.update(mode='teaching', pending_checkpoint=None,
                         current={'unit_id': point['unit_id'], 'step_id': point['step_id'],
                                  'objective': '继续原来的动机讲解'}, next_action=point['next_action'])
        course_tools.save_state(self.root, 'rl-demo', 'L05', candidate, 1)
        self.assertEqual(course_tools.resume(self.root, 'rl-demo', 'L05')['return_stack'], [])
        progress = read_yaml(self.root / 'courses/rl-demo/student-progress.yaml')
        self.assertTrue(all(item['mastery_level'] == 'unseen' for item in progress['concepts']))

    def test_invalid_update_and_revision_conflict_preserve_file(self):
        before = self.state_path.read_bytes()
        candidate = read_yaml(self.state_path)
        candidate['current']['step_id'] = 'S99'
        with self.assertRaisesRegex(ValueError, 'unknown unit/step'):
            course_tools.save_state(self.root, 'rl-demo', 'L05', candidate, 0)
        with self.assertRaisesRegex(ValueError, 'revision conflict'):
            course_tools.save_state(self.root, 'rl-demo', 'L05', candidate, 99)
        self.assertEqual(self.state_path.read_bytes(), before)

    def test_external_edit_with_same_revision_detected_by_hash(self):
        candidate = read_yaml(self.state_path)
        digest = hashlib.sha256(self.state_path.read_bytes()).hexdigest()
        with self.state_path.open('a') as stream:
            stream.write('\n# external edit\n')
        before = self.state_path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'hash conflict'):
            course_tools.save_state(self.root, 'rl-demo', 'L05', candidate, 0, digest)
        self.assertEqual(self.state_path.read_bytes(), before)

    def test_write_failure_preserves_previous_snapshot_and_cleans_temp(self):
        before = self.state_path.read_bytes()
        with patch.object(course_tools.os, 'replace', side_effect=PermissionError('test write failure')):
            with self.assertRaises(PermissionError):
                course_tools.save_state(self.root, 'rl-demo', 'L05', read_yaml(self.state_path), 0)
        self.assertEqual(self.state_path.read_bytes(), before)
        self.assertEqual(list(self.state_path.parent.glob('*.tmp')), [])

    def test_feedback_remains_pending_without_changing_planner_files(self):
        base = self.root / 'courses/rl-demo'
        before = {name: (base / name).read_bytes() for name in ('course.yaml', 'course-map.md')}
        course_tools.submit_feedback(self.root, 'rl-demo', 'L05', '测试前置关系问题',
                                     '请 Planner 核对来源后修订', evidence_refs=['test/L05'])
        items = read_yaml(base / 'global-feedback.yaml')['items']
        self.assertEqual(items[0]['status'], 'pending')
        self.assertEqual(course_tools.resume(self.root, 'rl-demo', 'L05')['pending_global_feedback'], 1)
        self.assertEqual(before, {name: (base / name).read_bytes() for name in before})

    @unittest.skipUnless(shutil.which('pdfinfo'), 'pdfinfo is an optional local PDF tool')
    def test_index_real_tiny_pdf_and_detect_replaced_source(self):
        # A self-contained one-page PDF fixture; never copy the user's copyrighted PDF.
        objects = [b'<< /Type /Catalog /Pages 2 0 R >>',
                   b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
                   b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 100] >>']
        payload = b'%PDF-1.4\n'
        offsets = [0]
        for number, obj in enumerate(objects, 1):
            offsets.append(len(payload))
            payload += f'{number} 0 obj\n'.encode() + obj + b'\nendobj\n'
        start = len(payload)
        payload += b'xref\n0 4\n0000000000 65535 f \n'
        for offset in offsets[1:]:
            payload += f'{offset:010d} 00000 n \n'.encode()
        payload += f'trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n'.encode()
        pdf = self.root / 'test.pdf'
        pdf.write_bytes(payload)
        base = course_tools.initialize(self.root, 'pdf-test', '测试 PDF')
        source = course_tools.add_pdf(self.root, 'pdf-test', pdf, 'slides', 'L01', '测试课时')
        self.assertEqual(source['count'], 1)
        self.assertEqual(source['fingerprint'], fingerprint(pdf))
        self.assertEqual(course_tools.resume(self.root, 'pdf-test', 'L01')['status'], 'not_started')
        with pdf.open('ab') as stream:
            stream.write(b'\n% changed\n')
        with self.assertRaisesRegex(ValueError, 'source file fingerprint mismatch'):
            course_tools.resume(self.root, 'pdf-test', 'L01')
        self.assertEqual(read_yaml(base / 'student-progress.yaml')['concepts'], [])


if __name__ == '__main__':
    unittest.main()
