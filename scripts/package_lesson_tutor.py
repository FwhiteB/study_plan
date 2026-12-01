#!/usr/bin/env python3
"""Export lesson-tutor with its sync workflow as a portable plugin ZIP.

No network, model calls, installation or publishing. Replaces generated output.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / '.agents' / 'skills' / 'lesson-tutor'
MANIFEST = {
    '$schema': 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json',
    'name': 'lesson-tutor',
    'version': '0.2.0',
    'description': 'Interactive course tutoring with GitHub progress synchronization.',
}


def package(output: Path) -> Path:
    files = [SKILL / 'SKILL.md', SKILL / 'agents' / 'openai.yaml',
             SKILL / 'references' / 'sync.md',
             SKILL / 'references' / 'sync-local-git.md',
             SKILL / 'references' / 'sync-github-work.md']
    for path in files:
        if not path.is_file():
            raise FileNotFoundError(f'Missing skill resource: {path}')
    output = output.resolve()
    if output.suffix.lower() != '.zip' or output.is_relative_to(SKILL):
        raise ValueError('Choose a .zip output outside the source skill directory')
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, 'w', compression=ZIP_DEFLATED) as archive:
        archive.writestr('lesson-tutor/plugin.json',
                         json.dumps(MANIFEST, ensure_ascii=False, indent=2) + '\n')
        for path in files:
            name = Path('lesson-tutor/skills/lesson-tutor') / path.relative_to(SKILL)
            archive.write(path, name.as_posix())
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path,
                        default=ROOT / 'private' / 'lesson-tutor-plugin.zip',
                        help='generated ZIP path; replaced if it exists')
    args = parser.parse_args()
    print(package(args.output))


if __name__ == '__main__':
    main()
