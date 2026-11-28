#!/usr/bin/env python3
"""Local YAML/reference checks, not an assessment of teaching effectiveness."""
from __future__ import annotations

import argparse
import hashlib
import re
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]*$')


def valid_id(value):
    return isinstance(value, str) and bool(ID.fullmatch(value))


def fingerprint(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return 'sha256:' + digest.hexdigest()


def read_yaml(path):
    obj = yaml.safe_load(Path(path).read_text(encoding='utf-8'))
    if not isinstance(obj, dict):
        raise ValueError(f'YAML must be mapping: {path}')
    return obj


def validate_course(course_id, root=ROOT, overrides=None, check_sources=False):
    """Return (errors, warnings). Overrides stage YAML objects without writing files."""
    root = Path(root).resolve()
    errors, warnings = [], []
    if not valid_id(course_id):
        return ['Invalid course_id'], []
    base = root / 'courses' / course_id
    staged = {Path(p).resolve(): value for p, value in (overrides or {}).items()}

    def error(loc, message):
        errors.append(f'{loc}: {message}')

    def required(obj, keys, loc):
        for key in keys:
            if key not in obj:
                error(loc, f'missing {key}')

    def load(path, top=True):
        try:
            obj = staged[path.resolve()] if path.resolve() in staged else read_yaml(path)
            if not isinstance(obj, dict):
                raise ValueError('YAML must be mapping')
        except (OSError, ValueError, yaml.YAMLError) as exc:
            error(path.relative_to(root), str(exc))
            return {}
        if top:
            required(obj, ['schema_version', 'course_id'], path.name)
            if obj.get('schema_version') != '1.0':
                error(path.name, 'schema_version should be string 1.0')
            if obj.get('course_id') != course_id:
                error(path.name, 'course_id mismatch')
        return obj

    def text_field(value, loc):
        if not isinstance(value, str) or not value.strip():
            error(loc, 'must be nonempty string')

    def enum(value, choices, loc):
        if value not in choices:
            error(loc, f'invalid value {value!r}; expected {", ".join(choices)}')

    def integer(value, minimum, loc):
        if type(value) is not int or value < minimum:
            error(loc, f'must be integer >= {minimum}')

    def array(value, loc):
        if not isinstance(value, list):
            error(loc, 'should be array')
            return []
        return value

    def records(value, loc):
        result, seen = [], set()
        for item in array(value, loc):
            if not isinstance(item, dict):
                error(loc, 'entry must be mapping')
                continue
            ident = item.get('id')
            if not valid_id(ident):
                error(loc, 'entry missing valid string id')
                continue
            if ident in seen:
                error(loc, f'duplicate id {ident}')
            seen.add(ident)
            result.append(item)
        return result

    def ids(value, loc):
        result = []
        for ident in array(value, loc):
            if not valid_id(ident):
                error(loc, 'must contain valid string IDs')
            else:
                result.append(ident)
        return result

    def timestamp(value, loc):
        if value is None:
            return
        try:
            if not isinstance(value, str) or datetime.fromisoformat(value.replace('Z', '+00:00')).utcoffset() is None:
                raise ValueError()
        except ValueError:
            error(loc, 'must be quoted ISO 8601 time with timezone, or null')

    course = load(base / 'course.yaml')
    progress = load(base / 'student-progress.yaml')
    reviews = load(base / 'review-queue.yaml')
    feedback = load(base / 'global-feedback.yaml')
    profile = load(root / 'tutor/student-profile.yaml', top=False)
    required(profile, ['schema_version', 'preferences', 'self_reported_background'], 'student-profile')
    if profile.get('schema_version') != '1.0':
        error('student-profile', 'schema_version should be string 1.0')
    for obj, keys, loc in [(course, ['title', 'sources', 'lessons'], 'course'),
                           (progress, ['concepts', 'lessons'], 'progress'),
                           (reviews, ['items'], 'reviews'), (feedback, ['items'], 'feedback')]:
        required(obj, keys, loc)
    sources = records(course.get('sources', []), 'course.sources')
    lessons = records(course.get('lessons', []), 'course.lessons')
    concepts = records(progress.get('concepts', []), 'progress.concepts')
    student_lessons = records(progress.get('lessons', []), 'progress.lessons')
    source_index = {item['id']: item for item in sources}
    lesson_ids = {item['id'] for item in lessons}
    concept_ids = {item['id'] for item in concepts}
    progress_index = {item['id']: item for item in student_lessons}

    for source in sources:
        loc = 'source.' + source['id']
        required(source, ['kind', 'title', 'location', 'fingerprint', 'available'], loc)
        if type(source.get('available')) is not bool:
            error(loc, 'available must be boolean')
        if source.get('count') is not None:
            integer(source['count'], 1, loc + '.count')
        for key in ('kind', 'title', 'location'):
            text_field(source.get(key), loc + '.' + key)
        if source.get('fingerprint') is not None:
            text_field(source['fingerprint'], loc + '.fingerprint')
        if check_sources and source.get('available') is True:
            location = source.get('location')
            if not isinstance(location, str) or '://' in location:
                warnings.append(f'{loc}: remote source not checked locally')
                continue
            try:
                actual = fingerprint(root / location)
                expected = source.get('fingerprint')
                if expected is None:
                    warnings.append(f'{loc}: fingerprint unknown')
                elif isinstance(expected, str) and actual.removeprefix('sha256:') != expected.removeprefix('sha256:'):
                    error(loc, 'source file fingerprint mismatch; recheck affected plans')
            except OSError as exc:
                error(loc, f'cannot read source: {exc}')

    for concept in concepts:
        loc = 'progress.concept.' + concept['id']
        required(concept, ['teaching_status', 'mastery_level', 'evidence', 'difficulties'], loc)
        enum(concept.get('teaching_status'), ['not_taught', 'in_progress', 'taught'], loc)
        enum(concept.get('mastery_level'), ['unseen', 'exposed', 'explained', 'applied', 'transferred'], loc)
        evidence = array(concept.get('evidence'), loc + '.evidence')
        observed = False
        for item in evidence:
            if not isinstance(item, dict):
                error(loc, 'evidence entry must be mapping')
                continue
            enum(item.get('type'), ['source', 'inference', 'observation'], loc + '.evidence.type')
            for key in ('ref', 'summary'):
                text_field(item.get(key), loc + '.evidence.' + key)
            observed |= item.get('type') == 'observation' and all(
                isinstance(item.get(k), str) and item[k].strip() for k in ('ref', 'summary'))
        if concept.get('mastery_level') in ('explained', 'applied', 'transferred') and not observed:
            error(loc, 'mastery requires evidence of student observation')
        array(concept.get('difficulties'), loc + '.difficulties')

    for item in student_lessons:
        if item['id'] not in lesson_ids:
            error('progress.lessons', f'unknown lesson {item["id"]}')
        enum(item.get('status'), ['not_started', 'in_progress', 'taught', 'review_needed'], 'progress.lesson.status')
        ids(item.get('completed_unit_ids'), 'progress.completed_unit_ids')

    for item in records(reviews.get('items', []), 'reviews.items'):
        required(item, ['concept_id', 'reason', 'prompt_type', 'status', 'due_at', 'evidence_refs'], 'review')
        if not isinstance(item.get('concept_id'), str) or item['concept_id'] not in concept_ids:
            error('review', f'unknown concept {item.get("concept_id")}')
        enum(item.get('status'), ['pending', 'done', 'snoozed'], 'review.status')
        timestamp(item.get('due_at'), 'review.due_at')
        array(item.get('evidence_refs'), 'review.evidence_refs')
    for item in records(feedback.get('items', []), 'feedback.items'):
        required(item, ['raised_by_lesson', 'type', 'severity', 'description', 'evidence_refs', 'suggested_action', 'status'], 'feedback')
        if not isinstance(item.get('raised_by_lesson'), str) or item['raised_by_lesson'] not in lesson_ids:
            error('feedback', f'unknown lesson {item.get("raised_by_lesson")}')
        enum(item.get('severity'), ['low', 'medium', 'high'], 'feedback.severity')
        enum(item.get('status'), ['pending', 'accepted', 'rejected'], 'feedback.status')
        array(item.get('evidence_refs'), 'feedback.evidence_refs')

    def references(refs, loc):
        for ref in array(refs, loc):
            if not isinstance(ref, dict):
                error(loc, 'source reference must be mapping')
                continue
            required(ref, ['source_id', 'source_kind', 'locator'], loc)
            sid = ref.get('source_id')
            source = source_index.get(sid) if isinstance(sid, str) else None
            if source is None:
                error(loc, f'unknown source {sid}')
                continue
            enum(ref.get('source_kind'), ['slide', 'pdf_page', 'section', 'lab', 'web'], loc + '.kind')
            locator = ref.get('locator')
            if ref.get('source_kind') in ('slide', 'pdf_page'):
                integer(locator, 1, loc + '.locator')
                if type(source.get('count')) is int and type(locator) is int and not 1 <= locator <= source['count']:
                    error(loc, f'locator {locator} out of range for {sid}')
            else:
                text_field(locator, loc + '.locator')

    for lesson in lessons:
        lid = lesson['id']
        required(lesson, ['title', 'source_ids', 'status'], lid)
        enum(lesson.get('status'), ['draft', 'planned', 'not_started', 'in_progress', 'taught', 'review_needed', 'completed'], lid + '.status')
        source_ids = ids(lesson.get('source_ids'), lid + '.source_ids')
        for sid in source_ids:
            if sid not in source_index:
                error(lid, f'unknown source_id {sid}')
        lesson_dir = base / 'lessons' / lid
        plan_path, state_path = lesson_dir / 'plan.yaml', lesson_dir / 'state.yaml'
        has_plan = plan_path.is_file() or plan_path.resolve() in staged
        has_state = state_path.is_file() or state_path.resolve() in staged
        active = (lesson.get('status') in ('in_progress', 'taught', 'review_needed', 'completed') or
                  progress_index.get(lid, {}).get('status') in ('in_progress', 'taught', 'review_needed'))
        if not has_plan and not has_state:
            if active:
                error(lid, 'active lesson needs plan.yaml and state.yaml')
            continue
        if has_plan != has_state:
            error(lid, 'plan.yaml and state.yaml must both exist')
            continue
        plan, state = load(plan_path), load(state_path)
        required(plan, ['lesson_id', 'revision', 'source_fingerprint', 'units'], lid + '.plan')
        required(state, ['lesson_id', 'revision', 'plan_revision', 'mode', 'current', 'return_stack',
                         'pending_checkpoint', 'open_questions', 'next_action', 'last_checkpoint_at'], lid + '.state')
        if plan.get('lesson_id') != lid or state.get('lesson_id') != lid:
            error(lid, 'lesson_id mismatch')
        integer(plan.get('revision'), 1, lid + '.plan.revision')
        integer(state.get('revision'), 0, lid + '.state.revision')
        if state.get('plan_revision') != plan.get('revision'):
            error(lid, 'state.plan_revision mismatches plan.revision')
        enum(state.get('mode'), ['teaching', 'discussion', 'prerequisite_repair', 'checking', 'review', 'lab', 'paused', 'completed'], lid + '.mode')
        versions = plan.get('source_fingerprint')
        if isinstance(versions, str) and len(source_ids) == 1:
            versions = {source_ids[0]: versions}
        if versions is not None and not isinstance(versions, dict):
            error(lid, 'source_fingerprint must be source_id mapping (or one-source legacy string)')
            versions = {}
        for sid in source_ids:
            expected = source_index.get(sid, {}).get('fingerprint')
            if expected is not None and (versions or {}).get(sid) != expected:
                error(lid, f'source_fingerprint mismatch for {sid}; recheck plan')
        if isinstance(versions, dict) and any(sid not in source_ids for sid in versions):
            error(lid, 'source_fingerprint contains source outside this lesson')
        steps, checkpoints = {}, set()
        units = records(plan.get('units'), lid + '.units')
        if not units:
            error(lid, 'plan needs at least one unit')
        for unit in units:
            uid = unit['id']
            loc = lid + '.' + uid
            required(unit, ['title', 'objective', 'priority', 'concept_ids', 'source_status', 'source_refs', 'steps'], loc)
            text_field(unit.get('objective'), loc + '.objective')
            enum(unit.get('priority'), ['core', 'support', 'optional'], loc + '.priority')
            enum(unit.get('source_status'), ['verified', 'unverified'], loc + '.source_status')
            for cid in ids(unit.get('concept_ids'), loc + '.concept_ids'):
                if cid not in concept_ids:
                    warnings.append(f'{loc}: concept {cid} not in student-progress yet')
            references(unit.get('source_refs'), loc)
            if unit.get('source_status') == 'verified' and not unit.get('source_refs'):
                error(loc, 'verified unit needs source_refs')
            if unit.get('source_status') == 'unverified' and unit.get('source_refs'):
                warnings.append(f'{loc}: unverified but references populated')
            for example in array(unit.get('examples', []), loc + '.examples'):
                if not isinstance(example, dict):
                    error(loc, 'example must be mapping')
                    continue
                references(example.get('source_refs', []), loc + '.example')
            unit_steps = records(unit.get('steps'), loc + '.steps')
            if not unit_steps:
                error(loc, 'unit needs at least one step')
            steps[uid] = {step['id'] for step in unit_steps}
            for step in unit_steps:
                required(step, ['goal', 'approach'], loc + '.step')
            for cp in records(unit.get('checkpoints', []), loc + '.checkpoints'):
                required(cp, ['kind', 'prompt', 'expected_evidence'], loc + '.checkpoint')
                enum(cp.get('kind'), ['check', 'bridge', 'transfer'], loc + '.checkpoint.kind')
                if cp['id'] in checkpoints:
                    error(lid, f'duplicate checkpoint {cp["id"]}')
                checkpoints.add(cp['id'])
        for unit in units:
            for step in array(unit.get('steps'), lid + '.steps'):
                cp_id = step.get('checkpoint_id') if isinstance(step, dict) else None
                if cp_id is not None and (not isinstance(cp_id, str) or cp_id not in checkpoints):
                    error(lid, 'step checkpoint_id does not exist')

        def valid_point(point):
            return (isinstance(point, dict) and isinstance(point.get('unit_id'), str) and
                    isinstance(point.get('step_id'), str) and point['step_id'] in steps.get(point['unit_id'], set()))

        if state.get('current') is not None and not valid_point(state['current']):
            error(lid, 'current points to unknown unit/step')
        for point in array(state.get('return_stack'), lid + '.return_stack'):
            if not valid_point(point):
                error(lid, 'invalid return_stack unit/step')
            elif not isinstance(point.get('next_action'), str) or not point['next_action'].strip():
                error(lid, 'return_stack needs next_action')
        pending = state.get('pending_checkpoint')
        if pending is not None and (not isinstance(pending, str) or pending not in checkpoints):
            error(lid, 'pending_checkpoint does not exist')
        array(state.get('open_questions'), lid + '.open_questions')
        text_field(state.get('next_action'), lid + '.next_action')
        if state.get('next_action') in ('继续', '继续学习'):
            error(lid, 'next_action must name a concrete next task')
        timestamp(state.get('last_checkpoint_at'), lid + '.last_checkpoint_at')
        for uid in ids(progress_index.get(lid, {}).get('completed_unit_ids', []), lid + '.completed_unit_ids'):
            if uid not in steps:
                error(lid, f'completed_unit_ids references unknown unit {uid}')
        if not (lesson_dir / 'summary.md').is_file():
            error(lid, 'summary.md missing')

    for name in ('tutor/teaching-policy.md', 'docs/data-schema.md', 'docs/execution-protocol.md', 'docs/acceptance-tests.md'):
        if not (root / name).is_file():
            error(name, 'Missing core document')
    return errors, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('course_id', help='course directory name under courses/')
    parser.add_argument('--check-sources', action='store_true', help='also hash available local source files')
    args = parser.parse_args()
    errors, warnings = validate_course(args.course_id, check_sources=args.check_sources)
    for message in warnings:
        print('WARN:', message)
    for message in errors:
        print('ERROR:', message)
    print(f'Validation: {len(errors)} error(s), {len(warnings)} warning(s)')
    if not errors:
        print('PASS — structural checks passed (not a scientific-content evaluation).')
    return bool(errors)


if __name__ == '__main__':
    raise SystemExit(main())
