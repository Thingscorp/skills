# Verification loop: harness ship cycle example

## Target and layer
Target: a harness ship loop itself (edit, build, test, visual proof,
deploy, claim), plus the screen state machine it ships. Ranked first
because owner interventions came from claims that outran their checks.
Metric: owner interventions per cycle, driven to zero by gating the
claim step.

Layer: Loop. One worker, one artifact stream, a mechanical stop, and
an independent monitor. A graph buys nothing here; parallel roles
would only multiply unverified claims.

## Sources (primary)
- Gastin & Oddoux, "Fast LTL to Büchi Automata Translation", CAV 2001:
  LTL to very weak alternating co-Büchi to generalized Büchi.
- Babiak, Kretinsky, Rehacek, Strejcek, "LTL to Büchi Automata
  Translation: Fast and More Deterministic", TACAS 2012 /
  arXiv:1201.0682 (full version): the GO01 pipeline improved at every
  step, implemented as LTL3BA on top of LTL2BA. Their "alternating"
  formula subclass: validity does not depend on any finite prefix,
  the prefix-invariance notion used below.
- Baier & Katoen, Principles of Model Checking, LTL/Büchi chapters:
  semantics of G/F over infinite words; safety properties are exactly
  the ones refutable on finite prefixes.
- Translator used for the bundled automata: LTL3BA 1.1.0 (the paper's
  tool) against BuDDy 2.4.

## Verdict semantics (LTL3, three-valued, on finite prefixes)
For a finite prefix u: verdict T if every infinite extension of u
satisfies the formula, F if every extension violates it, ? otherwise.
Monitor construction: Büchi automata A(phi) and A(not phi) from
LTL3BA; subset simulation of both over u; a state is live if it can
reach a cycle through an accepting state (per-edge letters are chosen
independently per position, so graph reachability with satisfiable
labels is exact). F when no reachable state of A(phi) is live; T when
no reachable state of A(not phi) is live; else ?. Safety formulas
below can be convicted (F) on finite prefixes but never finitely
confirmed (they stay ?), and the loop report must say so.

## Atomic propositions
Screen snapshots: hs (media node in stage host), hp (pop-out host),
hf (fullscreen host), dead (node disconnected, location unknown),
bfs (browser Fullscreen API active).
Cycle snapshots: built, tested, shot (viewport screenshot read by the
worker), srcok (changed glyphs byte-diffed against the named ground
truth source for that change), claim (a
success report sent to the owner), deployed, hm (live bundle hash
matches dist).

## Properties
P1 (screen safety):
  G( ((hs & !hp & !hf) | (!hs & hp & !hf) | (!hs & !hp & hf)) & !dead & !bfs )
  Exactly one host holds the node at all times; never dead; the
  browser fullscreen model never returns.

P2 (claim gate):
  G( claim -> (built & tested & shot & srcok) )
  No success claim is emitted in a state where any gate is unmet.

STOP (mechanical stop condition, mapped to the real success
criterion "the change is live and the report was earned"):
  halt-success at the first prefix where the monitor for
  G( !(deployed & hm) ) returns F (i.e. deployed & hm has occurred)
  AND P1 and P2 have returned no F on any prefix of the cycle trace.
  Any F on P1 or P2 halts the cycle as a violation with the violating
  prefix recorded; a claim letter is only permitted after STOP's
  deployed & hm letter.

## Suspension note (prefix-invariance)
Per Babiak et al., subformulas whose truth is prefix-invariant cannot
be decided by any finite prefix and the monitor must not pretend
otherwise: P1 and P2 are pure safety (their G bodies are per-letter
guards), so they convict finitely and otherwise suspend at ?. The
stop formula is a pure reachability dual and convicts exactly at the
stop letter. No subformula here needs deeper suspension handling;
if a future property adds an F under a G, its verdict stays ? until
the witness letter and the report must carry it as unproven.
