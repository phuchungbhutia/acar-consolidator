# Vendored Agent Skills

Skills used to build this repository, vendored so the repo is
self-contained (no need to reinstall them separately to reproduce the
workflow). Text files only — no binaries, media, or lockfiles.

| Skill | Role in this repo |
|---|---|
| [`acar-consolidator`](acar-consolidator/SKILL.md) | The governing editorial contract for the whole pipeline: local-first execution modes, currency/citation/numbering rules, 5C para structure, Appendix II–V schema, B&W chart rules. `acar_consolidator/` implements it. |

The copy at the repository root (`../SKILL.md`) and this vendored copy
are identical; keep them in sync when editing.

## Install

Project-local (this repo only):

```console
mkdir -p .agents/skills
cp -r skills/acar-consolidator .agents/skills/
```

Global (all projects):

```console
cp -r skills/acar-consolidator ~/.agents/skills/   # Windows: %USERPROFILE%\.agents\skills\
```
