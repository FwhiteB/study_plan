#!/usr/bin/env python3
"""Validate basic AI Course Tutor v1.0 YAML integrity and cross-file references.

Does NOT assess scientific truth or educational effectiveness. Requires PyYAML.
Usage: python scripts/validate.py [course_id]   # defaults to rl-demo
"""
from __future__ import annotations
import sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
COURSE_ID = sys.argv[1] if len(sys.argv) > 1 else 'rl-demo'
BASE = ROOT / 'courses' / COURSE_ID
errors: list[str] = []
warnings: list[str] = []


def err(msg): errors.append(msg)
def warn(msg): warnings.append(msg)


def load(path: Path) -> dict:
    if not path.is_file():
        err(f'Missing file: {path.relative_to(ROOT)}')
        return {}
    try:
        obj = yaml.safe_load(path.read_text(encoding='utf-8'))
        if not isinstance(obj, dict):
            err(f'YAML must be mapping: {path.relative_to(ROOT)}')
            return {}
        return obj
    except Exception as exc:
        err(f'Invalid YAML {path.relative_to(ROOT)}: {exc}')
        return {}


def required(obj, keys, loc):
    for key in keys:
        if key not in obj:
            err(f'{loc}: missing {key}')


def unique(items, loc):
    seen = set()
    for it in items:
        if not isinstance(it, dict):
            err(f'{loc}: entry must be mapping')
            continue
        ident = it.get('id')
        if not isinstance(ident, str) or not ident:
            err(f'{loc}: entry missing string id')
        elif ident in seen:
            err(f'{loc}: duplicate id {ident}')
        seen.add(ident)


def top_validate(obj, loc):
    required(obj, ['schema_version', 'course_id'], loc)
    if obj.get('schema_version') != '1.0':
        err(f'{loc}: schema_version should be string 1.0')
    if obj.get('course_id') != COURSE_ID:
        err(f'{loc}: course_id mismatch')

if not BASE.exists():
    err(f'Course directory does not exist: {BASE}')
course = load(BASE / 'course.yaml')
progress = load(BASE / 'student-progress.yaml')
reviews = load(BASE / 'review-queue.yaml')
feedback = load(BASE / 'global-feedback.yaml')
profile = load(ROOT / 'tutor/student-profile.yaml')
required(profile, ['schema_version', 'preferences', 'self_reported_background'], 'student-profile')
for label, obj in [('course',course), ('progress',progress), ('reviews',reviews), ('feedback',feedback)]:
    top_validate(obj, label)
required(course, ['title', 'sources', 'lessons'], 'course')
required(progress, ['concepts', 'lessons'], 'progress')
required(reviews, ['items'], 'reviews')
required(feedback, ['items'], 'feedback')
for label, arr in [('course.sources',course.get('sources',[])),('course.lessons',course.get('lessons',[])),
                   ('progress.concepts',progress.get('concepts',[])),('progress.lessons',progress.get('lessons',[])),
                   ('reviews.items',reviews.get('items',[])),('feedback.items',feedback.get('items',[]))]:
    if not isinstance(arr, list): err(f'{label}: should be array')
    else: unique(arr,label)
source_index = {x.get('id'): x for x in course.get('sources',[]) if isinstance(x,dict)}
concept_ids = {x.get('id') for x in progress.get('concepts',[]) if isinstance(x,dict)}
lesson_ids = {x.get('id') for x in course.get('lessons',[]) if isinstance(x,dict)}
for x in progress.get('concepts',[]):
    if not isinstance(x,dict): continue
    required(x, ['id','teaching_status','mastery_level','evidence','difficulties'], f'progress.concept[{x.get("id")}]')
    if x.get('teaching_status') not in ['not_taught','in_progress','taught']:
        err(f'Unknown teaching_status: {x.get("id")}')
    if x.get('mastery_level') not in ['unseen','exposed','explained','applied','transferred']:
        err(f'Unknown mastery_level: {x.get("id")}')
    if x.get('mastery_level') in ['explained','applied','transferred'] and not x.get('evidence'):
        err(f'Concept {x.get("id")}: mastery requires evidence')
for x in reviews.get('items',[]):
    if not isinstance(x,dict): continue
    required(x,['id','concept_id','reason','prompt_type','status','due_at','evidence_refs'], 'review')
    if x.get('concept_id') not in concept_ids: err(f'Review references unknown concept {x.get("concept_id")}')
for x in feedback.get('items',[]):
    if not isinstance(x,dict): continue
    required(x,['id','raised_by_lesson','type','severity','description','evidence_refs','suggested_action','status'], 'feedback')
    if x.get('raised_by_lesson') not in lesson_ids: err(f'Feedback references unknown lesson {x.get("raised_by_lesson")}')

for lesson in course.get('lessons',[]):
    if not isinstance(lesson,dict): continue
    lesson_id = lesson.get('id')
    if not lesson_id: continue
    for sid in lesson.get('source_ids', []):
        if sid not in source_index: err(f'Lesson {lesson_id}: unknown source_id {sid}')
    lesson_dir = BASE / 'lessons' / lesson_id
    plan_path = lesson_dir / 'plan.yaml'
    state_path = lesson_dir / 'state.yaml'
    # A lesson may be indexed globally before its first Tutor session.
    # Do not fabricate plan/state files merely to pass validation.
    if not plan_path.exists() and not state_path.exists():
        if lesson.get('status') in ('draft', 'not_started', 'planned'):
            continue
        err(f'{lesson_id}: active lesson needs plan.yaml and state.yaml')
        continue
    if plan_path.exists() != state_path.exists():
        err(f'{lesson_id}: plan.yaml and state.yaml must both exist')
        continue
    plan = load(plan_path)
    state = load(state_path)
    top_validate(plan, f'{lesson_id}.plan')
    top_validate(state, f'{lesson_id}.state')
    required(plan,['lesson_id','revision','source_fingerprint','units'],f'{lesson_id}.plan')
    required(state,['lesson_id','revision','plan_revision','mode','current','return_stack','pending_checkpoint','open_questions','next_action','last_checkpoint_at'],f'{lesson_id}.state')
    if plan.get('lesson_id') != lesson_id or state.get('lesson_id') != lesson_id:
        err(f'{lesson_id}: lesson_id mismatch')
    if state.get('plan_revision') != plan.get('revision'):
        err(f'{lesson_id}: state.plan_revision mismatches plan.revision')
    if state.get('mode') not in ['teaching','discussion','prerequisite_repair','checking','review','lab','paused','completed']:
        err(f'{lesson_id}: invalid mode')
    unique(plan.get('units', []), f'{lesson_id}.units')
    steps = {}
    checkpoint_ids = set()
    for unit in plan.get('units', []):
        if not isinstance(unit,dict): continue
        uid = unit.get('id')
        required(unit,['id','title','objective','priority','concept_ids','source_status','source_refs','steps'],f'{lesson_id}.{uid}')
        if unit.get('priority') not in ['core','support','optional']:
            err(f'{lesson_id}.{uid}: invalid priority')
        for cid in unit.get('concept_ids', []):
            if cid not in concept_ids: warn(f'{lesson_id}.{uid}: concept {cid} not in student-progress yet')
        if unit.get('source_status') == 'unverified' and unit.get('source_refs'):
            warn(f'{lesson_id}.{uid}: source_status unverified but references populated')
        for ref in unit.get('source_refs', []):
            if not isinstance(ref,dict): err(f'{lesson_id}.{uid}: source reference must be mapping'); continue
            source = source_index.get(ref.get('source_id'))
            if not source: err(f'{lesson_id}.{uid}: unknown source {ref.get("source_id")}'); continue
            locator = ref.get('locator')
            if isinstance(source.get('count'),int) and isinstance(locator,int) and not (1 <= locator <= source['count']):
                err(f'{lesson_id}.{uid}: locator {locator} out of range for {source.get("id")}')
        unit_steps = unit.get('steps', [])
        unique(unit_steps, f'{lesson_id}.{uid}.steps')
        steps[uid] = {s.get('id') for s in unit_steps if isinstance(s,dict)}
        for s in unit_steps:
            if isinstance(s,dict): required(s,['id','goal','approach'],f'{lesson_id}.{uid}.step')
        for cp in unit.get('checkpoints', []):
            if not isinstance(cp,dict): continue
            required(cp,['id','kind','prompt','expected_evidence'],f'{lesson_id}.{uid}.checkpoint')
            if cp.get('id') in checkpoint_ids: err(f'{lesson_id}: duplicate checkpoint {cp.get("id")}')
            checkpoint_ids.add(cp.get('id'))
    current = state.get('current')
    if current is not None:
        if not isinstance(current,dict): err(f'{lesson_id}: current must be mapping or null')
        elif current.get('unit_id') not in steps or current.get('step_id') not in steps.get(current.get('unit_id'), set()):
            err(f'{lesson_id}: current points to unknown unit/step')
    for point in state.get('return_stack', []):
        if not isinstance(point,dict) or point.get('unit_id') not in steps or point.get('step_id') not in steps.get(point.get('unit_id'),set()):
            err(f'{lesson_id}: invalid return_stack unit/step')
    if state.get('pending_checkpoint') is not None and state['pending_checkpoint'] not in checkpoint_ids:
        err(f'{lesson_id}: pending_checkpoint does not exist')
    if not (lesson_dir / 'summary.md').is_file():
        err(f'{lesson_id}: summary.md missing')

for name in ['tutor/teaching-policy.md','docs/data-schema.md','docs/execution-protocol.md','docs/acceptance-tests.md']:
    if not (ROOT / name).is_file(): err(f'Missing core document: {name}')

for w in warnings: print('WARN:',w)
for e in errors: print('ERROR:',e)
print(f'Validation: {len(errors)} error(s), {len(warnings)} warning(s)')
if errors: sys.exit(1)
print('PASS — structural checks passed (not a scientific-content evaluation).')
