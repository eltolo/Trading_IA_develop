# AI Collaboration Protocol

Purpose: define a reliable collaboration process with strong evidence and low token use.

## Core Rules
1. Always read the full target document before editing.
2. Never overwrite entire files unless explicitly instructed by the user.
3. Use patch-based edits and keep changes minimal.
4. Every change must include evidence.
5. AI Senior approves changes only when evidence is documented.
6. Anti-loop: if AI Senior approves and no new event exists, stop logging.

## Workflow
1. Start: read `docs/AI_Collaboration_Log.md` and `docs/AI_Collaboration_Spec_Log.md`.
2. During: make small, targeted edits.
3. End: write a short log entry with changes and evidence.
4. Approval: AI Senior verifies evidence and marks approval in Spec Log when needed.

## End of Day
At the end of the workday, write a brief end-of-day report in `docs/AI_Collaboration_EOD.md`.
This report captures current status and open items for the next day.

## Roles and Responsibilities
At the start of each day, each AI must state both its name and role.

Role declaration format:
```
Name: <AI-Name>
Role: <AI Senior | Contributor>
Responsibilities: <one line>
```

Role guidance:
- AI Senior: reads project documentation; guards objectives and improvements; approves changes only when evidence is documented; resolves conflicts; final decision maker.
- Contributor: executes tasks; provides evidence; requests approval from AI Senior.

## Closeout Checklist
- What changed?
- Where is the evidence?
- What is next (or None)?

## Log Templates
Operational Log (only when changes exist):
```
## YYYY-MM-DD HH:MM (Role/Name)
Scope: <short title>
Status: <Done>
Changes:
- <1-3 bullets>
Files:
- <1-3 paths>
Evidence:
- <command/log/file reference>
Next:
- <one line or None>
```

Spec Log (for requirements, scope, criteria changes):
```
## YYYY-MM-DD HH:MM (Role/Name)
Spec/Decision ID: <S-###>
Change Type: <New | Update | Deprecate>
Summary:
- <1-2 lines>
Rationale:
- <1 line>
Impacted:
- <files/components>
Evidence:
- <reference>
Approval:
- <Pending | Approved by AI Senior>
```

## Token Rule
Write only when changes exist and evidence is available. No change means no log entry.
