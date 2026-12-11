---
name: ltl-verified-loop
description: use this when a loop must prove progress with a translated LTL monitor over Spot or LTL3BA and a runtime verdict per cycle
license: MIT
metadata:
  portability: portable
---

# ltl-verified-loop

Build a cycle whose progress is decided by an automaton, not by a model reading its own output.

## When

- A workflow repeats and needs a mechanical stop condition.
- A success claim can outrun its checks and something must catch that.
- An LLM score is the only current verifier.
- You need ACCEPT or REJECT plus a violating prefix from a trace.

## Layer rule

Pick exactly one layer: Prompt, Agent, Loop, or Graph. Write the concrete capability that makes every simpler layer fail on this task.

- Prompt fails when the check must read state from a previous run.
- Agent fails when the worker also grades the result.
- Loop is correct for one artifact stream, one mechanical stop, one monitor.
- Graph is correct only with specialized roles, parallelism, handoffs, or recovery paths.

Default to Loop. A graph must earn itself.

## Gate first: blast radius

Decide reversibility before any score exists.

- Reversible and contained (draft, local file, read-only probe): may auto open on a monitor ACCEPT.
- Hard to reverse (publish, delete, spend, production write, owner facing claim): never auto opens on any score. A human sits there.

Confidence never opens a gate. Only an ACCEPT on a trace, applied to a reversible action, does.

## Step 1: write the formulas before work starts

Three groups, all LTL over trace letters. One letter per phase, and each letter carries the propositions that are true in that phase.

- STOP, completion, as F formulas over evidence. Example: `(F end) & (F logwrite) & (F statewrite)`.
- SAFE, one G formula per invariant. Example: `G !prodtest`, `G (claim -> (tested & shot & srcok))`, `G (push -> tribunal)`.
- LIVE, progress obligations. Example: `G (start -> F end)`, `G (cand -> F scored)`.

Design rule: a letter that makes a claim carries its evidence in the same letter, so every invariant stays future only. PHI = STOP & SAFE & LIVE, and that one formula is what gets translated.

## Step 2: translate, and show the output

Two proven routes.

- Spot: `ltl2tgba -H phi.ltl > phi.hoa`.
- LTL3BA: `ltl3ba -H3 -f phi.ltl > phi.hoa`. Use `&&` and `||`. A single `&` or `|` is a parse error. BuDDy must be on LD_LIBRARY_PATH.

Check the prefix invariant suspension condition (every branch holds at least one G and one F, except left children of U and R) and state in writing whether it applies. Do not assume it.

Record translator name and version, formula text, state count, transition count, acceptance condition. No translation output, no step.

## Step 3: monitor semantics

The monitor parses the HOA automaton and simulates all runs over the trace on the fly by subset construction.

- Bad prefix: if the live subset empties at step k, REJECT with `trace[:k+1]`. This is a safety violation, refutable on a finite prefix.
- End of trace: extend with the empty letter forever. ACCEPT only if some live state can reach an accepting cycle reading empty letters. Otherwise REJECT with the whole trace, liveness obligation undischarged.
- The empty letter is what separates accept from suspend. A run that goes quiet does not discharge an F obligation by stopping.

Interface: `references/monitor.py run phi.hoa notphi.hoa trace.json` prints one JSON verdict with per-letter T, F, or `?` and the first falsifying letter. `references/monitor.py selftest` differential-tests the bundled automata against direct semantics. Cost target: 0 LLM tokens, seconds per trace.

Three valued note: pure safety formulas convict finitely and otherwise stay suspended at `?`. Report `?` as unproven, never as proven.

## Step 4: validate on three traces before cycle 1

Stop here if you cannot show all three.

1. Satisfying trace: ACCEPT.
2. Liveness violation: REJECT at end of trace, obligation undischarged.
3. Safety violation: REJECT at the exact step where a guard letter is missing its evidence letter.

Keep them in `traces/` and rerun them after every monitor edit.

## Step 5: differential test

Implement direct formula semantics over finite traces for the same propositions, then compare on a few hundred random traces per formula. Require identical verdicts and identical reject steps. A mismatch is a monitor bug until proven otherwise.

## Step 6: persistent store

Name one store: file, key value entry, or database row. Read it at cycle start and write it at cycle end. It holds counts, the last verdict, and the single next change that alters a value the monitor reads. Progress must survive context loss and process restart.

## Step 7: run cycle 1 on real inputs

Read state, measure, act, build the trace truthfully from what the cycle actually did, run the monitor, emit the report, write state. No reconstructed traces.

## Step 8: driver proof

A loop that only runs when a human asks is not a loop.

- Create a scheduled driver: cron, systemd timer, or CI schedule.
- One firing runs exactly one cycle.
- Trigger one real firing and show its run record and the cycle report it produced.
- A schedule with zero runs is a claim, not a loop.
- The driver stops itself only when STOP fires, and says so.

## Cycle report fields

- LTL formulas in force.
- Monitor verdict and violating prefix, if any.
- Persistent store key read and key written.
- Cost versus the stated numeric guard.
- Artifact produced.
- Single next change that alters a value the monitor reads.

A cycle begins only after the previous report exists.

## Graph rules

Use only when a loop genuinely fails the task.

Four node types, no more: splitter, worker, code node, gate. A code node is not a model: merge, rank, dedupe, and format in code. An edge exists only if the next node reads the previous node output; otherwise run the nodes in parallel.

Two return paths, both required.

- Short correction: returns only the single failed unit, with unit, verdict, reason, evidence, and scope. Capped at 3 attempts.
- Long learning: turns each accepted result into a rule fed back to the splitter.

Build order: gate first, then lanes, then the learning edge. A human sits only at the highest consequence, lowest reversibility step.

## Rejection conditions

Reject the step if any hold.

- Stop condition is not an LTL formula.
- No translation output shown.
- No trace validation shown.
- The only verdict is an LLM score.
- The cycle produces no artifact the monitor can consume.
- The next action does not change a value the monitor reads.
- A suspended `?` is reported as proven.
- A driver is claimed but no firing record exists.

## Worked example summary

Hubzz parity push. The home directory holds formulas.md, phi.hoa, monitor.py, measure.py, traces/, state.json, and cycle reports. SAFE: `G !prodtest`, `G (claim -> tested & shot & surface)`, `G (push -> tribunal)`, `G (completeclaim -> allrows & gateok & driftok)`. STOP: `F end & F logwrite & F statewrite`. LIVE: `G (start -> F end)`. LTL3BA -H3 gave 8 states, Acceptance 1 Inf(0), 15 propositions. Three traces behaved as specified: ACCEPT, liveness REJECT, safety REJECT at step 3. Cycle 001 read the real 525 row sheet (509 tested, 15 tests written, 1 archived, 21 open deltas) and returned ACCEPT with no completion claim made, because the completion guard blocked it. A daily driver then ran one cycle per day and reported only on REJECT, material change, or stop.

## Test record

Recorded runs from the handoff, not new proof for this revision. Neither was re-executed while editing this file.

- Hubzz parity push: LTL3BA -H3 output, 8 states. Traces: ACCEPT, liveness REJECT, safety REJECT at step 3 on a claim letter missing its screenshot proposition.
- Shopping watch loop: combined stop, no buy, report on judge pull, and every candidate scored into one 16 state automaton. The monitor caught a report that followed a judge rejection at step 5, in about 0.3 seconds, at 0 LLM tokens.

Treat both as historical evidence for the method. Rerun `traces/` before citing either as current.

## Bundled files

- `references/monitor.py`: HOA parser, subset simulation, bad prefix reject, empty letter liveness check, JSON verdict, exit codes.
- `references/properties-example.md`: worked STOP, SAFE, and LIVE formulas with their trace letters.
- `automata/P1.hoa`, `automata/P2.hoa`, `automata/STOP.hoa`, `automata/notP1.hoa`, `automata/notP2.hoa`, `automata/notSTOP.hoa`: translated automata for the example properties and their negations.
- `traces/T1_claim_good.json`, `traces/T2_claim_bad.json`, `traces/T3_screen_dead.json`, `traces/T4_screen_good.json`: validation traces. T1 and T4 stay suspended at `?` with no falsification. T2 falsifies at letter 4. T3 falsifies at letter 3.

## Anti-patterns

- Soft goals (make it better) with no formula.
- Self grading, or an LLM score as the only verifier.
- Skipping the three trace validation.
- Reporting `?` as proven.
- Building a graph when a loop suffices.
- Reconstructed traces that do not match what ran.
- A schedule with no firing record.
- Auto opening a hard to reverse action on a high score.

## Related

ralph-loop, quality-loop, review, to-spec
