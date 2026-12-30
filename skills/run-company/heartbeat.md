Daily ops for <Company> in <folder>. Read COMPANY.md, OWNER.md and GOAL.md first; the run-company skill applies.
1. Numbers: refresh every KPI from its real source and update the Numbers table (figure first, at most 15 words a cell); then `python3 -I ~/.agents/skills/run-company/scripts/effort.py .`: on STALLED, change the bet, the offer or the channel, or slow the loop, and write the Decision line.
2. Inbox, reviews and DMs: answer what OWNER.md allows; defects become product rows; questions asked twice become FAQ rows.
3. Sales: send every follow-up due today from sales/pipeline.md; log replies.
4. Money: note any new charge in money/ledger.md; stop if a cap would be exceeded and make it an owner action.
5. If time remains, take the single highest-leverage row and do it with evidence.
6. Update rows and one Log line, commit, push.
Nothing changed and nothing to do: reply "no change" and end.
Something changed: the run-company report (under 10 lines) with at most one bold NEEDS YOU line, last.
Never edit this prompt. State lives in COMPANY.md and .runtime/, never here.
Turn this automation off when COMPANY.md Stage is paused.
