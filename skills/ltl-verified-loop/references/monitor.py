#!/usr/bin/env python3
"""LTL3 runtime monitor over Buchi automata produced by LTL3BA 1.1.0.

Construction (Bauer/Leucker/Schallhart LTL3 semantics, automata per
Gastin & Oddoux CAV 2001 as improved by Babiak et al. TACAS 2012):
for formula phi, build A(phi) and A(not phi). Simulate both on the
finite prefix by subset construction. A state is live when it can
reach a cycle through an accepting state over satisfiable labels
(letters are chosen independently per position, so graph reachability
is exact). Verdict per prefix:
  F  if no reachable state of A(phi) is live   (all extensions violate)
  T  if no reachable state of A(not phi) is live (all extensions satisfy)
  ?  otherwise                                  (suspended, unproven)

Usage:
  monitor.py stats <hoa>
  monitor.py run <phi.hoa> <notphi.hoa> <trace.json>
  monitor.py selftest
Trace JSON: {"name": str, "letters": [{"ap": true, ...}, ...]}
APs absent from a letter are false.
"""
import itertools
import json
import pathlib
import random
import sys


# ---------- HOA parsing (subset emitted by LTL3BA -H3) ----------

def tokenize_label(s):
    toks, i = [], 0
    while i < len(s):
        c = s[i]
        if c.isspace():
            i += 1
        elif c in "!&|()":
            toks.append(c)
            i += 1
        elif c.isdigit():
            j = i
            while j < len(s) and s[j].isdigit():
                j += 1
            toks.append(int(s[i:j]))
            i = j
        elif c == "t":
            toks.append("t")
            i += 1
        elif c == "f":
            toks.append("f")
            i += 1
        else:
            raise ValueError(f"bad label char {c!r} in {s!r}")
    return toks


class LabelParser:
    def __init__(self, toks):
        self.toks = toks
        self.pos = 0

    def peek(self):
        return self.toks[self.pos] if self.pos < len(self.toks) else None

    def parse(self):
        node = self.parse_or()
        if self.pos != len(self.toks):
            raise ValueError("trailing label tokens")
        return node

    def parse_or(self):
        node = self.parse_and()
        while self.peek() == "|":
            self.pos += 1
            node = ("or", node, self.parse_and())
        return node

    def parse_and(self):
        node = self.parse_atom()
        while self.peek() == "&":
            self.pos += 1
            node = ("and", node, self.parse_atom())
        return node

    def parse_atom(self):
        t = self.peek()
        if t == "!":
            self.pos += 1
            return ("not", self.parse_atom())
        if t == "(":
            self.pos += 1
            node = self.parse_or()
            assert self.peek() == ")"
            self.pos += 1
            return node
        self.pos += 1
        if t == "t":
            return ("const", True)
        if t == "f":
            return ("const", False)
        return ("ap", t)


def eval_label(node, letter_idx):
    kind = node[0]
    if kind == "const":
        return node[1]
    if kind == "ap":
        return node[1] in letter_idx
    if kind == "not":
        return not eval_label(node[1], letter_idx)
    if kind == "and":
        return eval_label(node[1], letter_idx) and eval_label(node[2], letter_idx)
    if kind == "or":
        return eval_label(node[1], letter_idx) or eval_label(node[2], letter_idx)
    raise ValueError(kind)


def parse_hoa(path):
    aps, nstates, start = [], 0, 0
    states = {}
    cur = None
    in_body = False
    for raw in open(path):
        line = raw.strip()
        if line.startswith("AP:"):
            parts = line.split('"')
            aps = [parts[i] for i in range(1, len(parts), 2)]
        elif line.startswith("States:"):
            nstates = int(line.split()[1])
        elif line.startswith("Start:"):
            start = int(line.split()[1])
        elif line == "--BODY--":
            in_body = True
        elif line == "--END--":
            in_body = False
        elif in_body and line.startswith("State:"):
            cur = int(line.split()[1])
            states[cur] = {"acc": "{0}" in line, "trans": []}
        elif in_body and cur is not None and line:
            # "[label] target" or bare "target"
            if line.startswith("["):
                end = line.index("]")
                ast = LabelParser(tokenize_label(line[1:end])).parse()
                tgt = int(line[end + 1:].strip().split()[0])
            else:
                ast = ("const", True)
                tgt = int(line.split()[0])
            states[cur]["trans"].append((ast, tgt))
    return {"aps": aps, "nstates": nstates, "start": start, "states": states}


# ---------- automaton analysis ----------

def all_letters(n):
    return [set(i for i in range(n) if mask >> i & 1) for mask in range(2 ** n)]


def live_states(aut):
    """States that can reach a cycle through an accepting state,
    using only transitions whose label is satisfiable."""
    n = len(aut["aps"])
    letters = all_letters(n)
    edges = {q: set() for q in aut["states"]}
    for q, st in aut["states"].items():
        for ast, tgt in st["trans"]:
            if any(eval_label(ast, l) for l in letters):
                edges[q].add(tgt)
    # Tarjan SCC
    index, low, onstk, stk, sccs = {}, {}, set(), [], []
    counter = [0]

    def strongconnect(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stk.append(v)
        onstk.add(v)
        for w in edges[v]:
            if w not in index:
                strongconnect(w)
                low[v] = min(low[v], low[w])
            elif w in onstk:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            scc = []
            while True:
                w = stk.pop()
                onstk.discard(w)
                scc.append(w)
                if w == v:
                    break
            sccs.append(scc)

    sys.setrecursionlimit(10000)
    for v in aut["states"]:
        if v not in index:
            strongconnect(v)
    good_sccs = set()
    for i, scc in enumerate(sccs):
        has_cycle = len(scc) > 1 or any(q in edges[q] for q in scc)
        has_acc = any(aut["states"][q]["acc"] for q in scc)
        if has_cycle and has_acc:
            good_sccs.add(i)
    scc_of = {}
    for i, scc in enumerate(sccs):
        for q in scc:
            scc_of[q] = i
    live = set()
    changed = True
    rev = {q: set() for q in aut["states"]}
    for q in aut["states"]:
        for t in edges[q]:
            rev[t].add(q)
    frontier = [q for i in good_sccs for q in sccs[i]]
    live.update(frontier)
    while frontier:
        nxt = []
        for q in frontier:
            for p in rev[q]:
                if p not in live:
                    live.add(p)
                    nxt.append(p)
        frontier = nxt
    return live


def step(aut, poss, letter_idx):
    out = set()
    for q in poss:
        for ast, tgt in aut["states"][q]["trans"]:
            if eval_label(ast, letter_idx):
                out.add(tgt)
    return out


def monitor(phi, notphi, letters_named):
    live_phi = live_states(phi)
    live_not = live_states(notphi)
    poss_phi = {phi["start"]}
    poss_not = {notphi["start"]}
    verdicts = []
    for letter in letters_named:
        li_phi = {phi["aps"].index(a) for a, v in letter.items()
                  if v and a in phi["aps"]}
        li_not = {notphi["aps"].index(a) for a, v in letter.items()
                  if v and a in notphi["aps"]}
        poss_phi = step(phi, poss_phi, li_phi)
        poss_not = step(notphi, poss_not, li_not)
        if not (poss_phi & live_phi):
            verdicts.append("F")
        elif not (poss_not & live_not):
            verdicts.append("T")
        else:
            verdicts.append("?")
    return verdicts


def stats(aut):
    n = len(aut["aps"])
    letters = all_letters(n)
    trans = sum(len(st["trans"]) for st in aut["states"].values())
    deterministic = True
    for st in aut["states"].values():
        for (a1, _), (a2, _) in itertools.combinations(st["trans"], 2):
            if any(eval_label(a1, l) and eval_label(a2, l) for l in letters):
                deterministic = False
    complete = True
    for st in aut["states"].values():
        for l in letters:
            if not any(eval_label(ast, l) for ast, _ in st["trans"]):
                complete = False
    return {"states": aut["nstates"], "transitions": trans,
            "aps": aut["aps"], "deterministic": deterministic,
            "complete": complete}


# ---------- direct semantics for differential selftest ----------

def p1_letter(l):
    hs, hp, hf = l.get("hs", False), l.get("hp", False), l.get("hf", False)
    one = (hs + hp + hf) == 1
    return one and not l.get("dead", False) and not l.get("bfs", False)


def p2_letter(l):
    if not l.get("claim", False):
        return True
    return all(l.get(k, False) for k in ("built", "tested", "shot", "srcok"))


def stop_letter(l):
    return not (l.get("deployed", False) and l.get("hm", False))


GUARDS = {"P1": p1_letter, "P2": p2_letter, "STOP": stop_letter}


def selftest(base):
    """For safety formulas G(guard), the LTL3 verdict is F exactly at
    the first letter breaking the guard, ? before it. Differential
    check of the automaton monitor against direct evaluation on
    random traces."""
    random.seed(20261028)
    aps = {"P1": ["hs", "hp", "hf", "dead", "bfs"],
           "P2": ["built", "tested", "shot", "srcok", "claim"],
           "STOP": ["deployed", "hm"]}
    for name, guard in GUARDS.items():
        phi = parse_hoa(f"{base}/automata/{name}.hoa")
        notphi = parse_hoa(f"{base}/automata/not{name}.hoa")
        for trial in range(300):
            letters = []
            for _ in range(random.randint(1, 8)):
                letters.append({a: random.random() < 0.4 for a in aps[name]})
            got = monitor(phi, notphi, letters)
            want = []
            broken = False
            for l in letters:
                if broken or not guard(l):
                    broken = True
                    want.append("F")
                else:
                    want.append("?")
            assert got == want, (name, letters, got, want)
        print(f"selftest {name}: 300 random traces, monitor == direct semantics")
    print("selftest OK")


def main():
    base = str(pathlib.Path(__file__).resolve().parent.parent)
    if sys.argv[1] == "stats":
        print(json.dumps(stats(parse_hoa(sys.argv[2])), indent=1))
    elif sys.argv[1] == "run":
        phi = parse_hoa(sys.argv[2])
        notphi = parse_hoa(sys.argv[3])
        trace = json.load(open(sys.argv[4]))
        verdicts = monitor(phi, notphi, trace["letters"])
        first_f = verdicts.index("F") + 1 if "F" in verdicts else None
        print(json.dumps({"trace": trace["name"], "verdicts": verdicts,
                          "first_F_at_letter": first_f}, indent=1))
    elif sys.argv[1] == "selftest":
        selftest(base)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
