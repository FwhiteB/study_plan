#!/usr/bin/env python3
"""Small local helpers for Codex. No model calls, scheduling, or network access."""
from __future__ import annotations

import argparse
import copy
import hashlib
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import yaml

from validate import ROOT, fingerprint, read_yaml, valid_id, validate_course


def checked_id(value):
    if not valid_id(value):
        raise ValueError(f'Invalid ID: {value!r}')
    return value


def dump(obj):
    return yaml.safe_dump(obj, allow_unicode=True, sort_keys=False).encode('utf-8')


def ensure_valid(root, course_id, overrides=None, check_sources=False):
    errors, warnings = validate_course(course_id, root, overrides, check_sources)
    if errors:
        raise ValueError('\n'.join(errors))
    return warnings


def replace_yaml(root, course_id, path, obj, before):
    """Single-writer optimistic check; not a multi-file transaction or a lock."""
    ensure_valid(root, course_id, {path: obj})
    payload = dump(obj)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.' + path.name,
                                         suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if path.read_bytes() != before:
            raise ValueError('File changed while preparing update; reload and compare before saving')
        os.replace(temporary, path)
        if path.read_bytes() != payload:
            raise OSError('Read-back mismatch; saved state could not be confirmed')
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def initialize(root, course_id, title):
    course_id = checked_id(course_id)
    base = Path(root) / 'courses' / course_id
    common = {'schema_version': '1.0', 'course_id': course_id}
    # Exclusive directory creation: never merge with or overwrite existing records.
    base.mkdir(parents=True, exist_ok=False)
    for directory in ('slides', 'labs'):
        (base / 'materials' / directory).mkdir(parents=True)
    files = {
        'course.yaml': {**common, 'title': title, 'materials_status': 'missing', 'sources': [], 'lessons': []},
        'student-progress.yaml': {**common, 'concepts': [], 'lessons': []},
        'review-queue.yaml': {**common, 'items': []},
        'global-feedback.yaml': {**common, 'items': []},
    }
    for name, obj in files.items():
        with (base / name).open('xb') as stream:
            stream.write(dump(obj))
    (base / 'course-map.md').write_text(
        f'# {title}\n\n尚未分析真实资料。课程目标、重点、知识关系与课时指导待 Planner 核实。\n', encoding='utf-8')
    ensure_valid(root, course_id)
    return base


def add_pdf(root, course_id, pdf, source_id, lesson_id, title):
    """Index actual local bytes and pdfinfo page count; do not invent an analysis."""
    course_id, source_id, lesson_id = map(checked_id, (course_id, source_id, lesson_id))
    root, pdf = Path(root).resolve(), Path(pdf).resolve()
    if not pdf.is_file():
        raise ValueError(f'PDF not found: {pdf}')
    if pdf.suffix.lower() != '.pdf':
        raise ValueError('add-pdf accepts PDF files only')
    before_hash = fingerprint(pdf)
    info = subprocess.run(['pdfinfo', str(pdf)], capture_output=True, text=True,
                          check=True, timeout=30, env={**os.environ, 'LC_ALL': 'C'})
    match = re.search(r'^Pages:\s+(\d+)\s*$', info.stdout, re.MULTILINE)
    if match is None:
        raise ValueError('Could not verify PDF page count')
    if fingerprint(pdf) != before_hash:
        raise ValueError('PDF changed while indexing; retry after the file is stable')
    path = root / 'courses' / course_id / 'course.yaml'
    before = path.read_bytes()
    course = yaml.safe_load(before)
    ensure_valid(root, course_id)
    if any(item['id'] == source_id for item in course['sources']):
        raise ValueError('Source ID already exists; Planner must review source updates explicitly')
    try:
        location = str(pdf.relative_to(root))
    except ValueError:
        location = str(pdf)
    course['sources'].append({'id': source_id, 'kind': 'pdf_page', 'title': title,
                              'location': location, 'fingerprint': before_hash,
                              'available': True, 'count': int(match[1])})
    lesson = next((item for item in course['lessons'] if item['id'] == lesson_id), None)
    if lesson is None:
        course['lessons'].append({'id': lesson_id, 'title': title,
                                  'source_ids': [source_id], 'status': 'planned'})
    else:
        lesson['source_ids'].append(source_id)
    course['materials_status'] = 'partial'
    replace_yaml(root, course_id, path, course, before)
    return course['sources'][-1]


def resume(root, course_id, lesson_id):
    course_id, lesson_id = map(checked_id, (course_id, lesson_id))
    ensure_valid(root, course_id, check_sources=True)
    base = Path(root) / 'courses' / course_id
    course = read_yaml(base / 'course.yaml')
    lesson = next((item for item in course['lessons'] if item['id'] == lesson_id), None)
    if lesson is None:
        raise ValueError(f'Unknown lesson: {lesson_id}')
    directory = base / 'lessons' / lesson_id
    pending = sum(item['status'] == 'pending' for item in read_yaml(base / 'global-feedback.yaml')['items'])
    if not (directory / 'state.yaml').is_file():
        return {'lesson_id': lesson_id, 'status': 'not_started',
                'next_action': '由 lesson-tutor 核实本课原始资料并建立 plan.yaml/state.yaml/summary.md。',
                'source_ids': lesson['source_ids'], 'pending_global_feedback': pending}
    state_bytes = (directory / 'state.yaml').read_bytes()
    state = yaml.safe_load(state_bytes)
    return {'lesson_id': lesson_id, 'revision': state['revision'],
            'state_sha256': hashlib.sha256(state_bytes).hexdigest(),
            'mode': state['mode'], 'current': state['current'],
            'pending_checkpoint': state['pending_checkpoint'], 'return_stack': state['return_stack'],
            'open_questions': state['open_questions'], 'next_action': state['next_action'],
            'source_ids': lesson['source_ids'], 'pending_global_feedback': pending}


def save_state(root, course_id, lesson_id, candidate, expected_revision, expected_sha256=None):
    course_id, lesson_id = map(checked_id, (course_id, lesson_id))
    course = read_yaml(Path(root) / 'courses' / course_id / 'course.yaml')
    if not any(isinstance(item, dict) and item.get('id') == lesson_id
               for item in course.get('lessons', [])):
        raise ValueError(f'Unknown lesson: {lesson_id}')
    path = Path(root) / 'courses' / course_id / 'lessons' / lesson_id / 'state.yaml'
    before = path.read_bytes()
    old = yaml.safe_load(before)
    if not isinstance(old, dict) or not isinstance(candidate, dict):
        raise ValueError('Current and candidate state must be YAML mappings')
    if old.get('revision') != expected_revision:
        raise ValueError('State revision conflict; reload and compare before saving')
    if expected_sha256 is not None and hashlib.sha256(before).hexdigest() != expected_sha256:
        raise ValueError('State hash conflict; reload and compare before saving')
    obj = copy.deepcopy(candidate)
    if obj.get('course_id') != course_id or obj.get('lesson_id') != lesson_id:
        raise ValueError('Candidate course_id/lesson_id mismatch')
    if obj.get('revision') != expected_revision:
        raise ValueError('Candidate must retain the read revision; save-state increments it')
    obj['revision'] = expected_revision + 1
    obj['last_checkpoint_at'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
    replace_yaml(root, course_id, path, obj, before)
    return obj


def submit_feedback(root, course_id, lesson_id, description, suggested_action, severity='medium', evidence_refs=None):
    course_id, lesson_id = map(checked_id, (course_id, lesson_id))
    ensure_valid(root, course_id)
    path = Path(root) / 'courses' / course_id / 'global-feedback.yaml'
    before = path.read_bytes()
    obj = yaml.safe_load(before)
    ident = 'feedback-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
    obj['items'].append({'id': ident, 'raised_by_lesson': lesson_id, 'type': 'course_revision',
                         'severity': severity, 'description': description,
                         'evidence_refs': evidence_refs or [], 'suggested_action': suggested_action,
                         'status': 'pending'})
    replace_yaml(root, course_id, path, obj, before)
    return ident


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    init = sub.add_parser('init', help='create a new empty course, refuse existing directory')
    init.add_argument('course_id')
    init.add_argument('--title', required=True)
    add = sub.add_parser('add-pdf', help='index one local PDF; does not analyze or teach it')
    add.add_argument('course_id')
    add.add_argument('pdf', type=Path)
    add.add_argument('--source-id', required=True)
    add.add_argument('--lesson-id', required=True)
    add.add_argument('--title', required=True)
    restore = sub.add_parser('resume', help='check sources and print the saved return point')
    restore.add_argument('course_id')
    restore.add_argument('lesson_id')
    save = sub.add_parser('save-state', help='validate, increment revision, replace and read back')
    save.add_argument('course_id')
    save.add_argument('lesson_id')
    save.add_argument('--from', dest='candidate', type=Path, required=True)
    save.add_argument('--expected-revision', type=int, required=True)
    save.add_argument('--expected-sha256')
    feedback = sub.add_parser('feedback', help='submit pending feedback; never starts Planner')
    feedback.add_argument('course_id')
    feedback.add_argument('lesson_id')
    feedback.add_argument('--description', required=True)
    feedback.add_argument('--suggested-action', required=True)
    feedback.add_argument('--severity', choices=['low', 'medium', 'high'], default='medium')
    feedback.add_argument('--evidence-ref', action='append', default=[])
    args = parser.parse_args()
    try:
        if args.command == 'init':
            print('Created:', initialize(ROOT, args.course_id, args.title))
        elif args.command == 'add-pdf':
            print(yaml.safe_dump(add_pdf(ROOT, args.course_id, args.pdf, args.source_id, args.lesson_id, args.title), allow_unicode=True, sort_keys=False))
        elif args.command == 'resume':
            print(yaml.safe_dump(resume(ROOT, args.course_id, args.lesson_id), allow_unicode=True, sort_keys=False))
        elif args.command == 'save-state':
            state = save_state(ROOT, args.course_id, args.lesson_id, read_yaml(args.candidate),
                               args.expected_revision, args.expected_sha256)
            print(f'Saved and read back state revision {state["revision"]}')
        else:
            ident = submit_feedback(ROOT, args.course_id, args.lesson_id, args.description,
                                    args.suggested_action, args.severity, args.evidence_ref)
            print(f'Saved pending feedback {ident}. 请在合适时手动启动 $course-planner 审核。')
    except (OSError, ValueError, yaml.YAMLError, subprocess.SubprocessError) as exc:
        print(f'ERROR: {exc}')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
