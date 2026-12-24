"""Deterministic dependency reachability and changed-code risk scoring."""
import re
from collections import defaultdict, deque

MAX_NODES = 250  # Demo proposal: expand graph capacity
MAX_DIFF = 180_000

def parse_diff(diff):
    if not isinstance(diff, str) or len(diff) > MAX_DIFF:
        raise ValueError("Diff must be text, at most 180,000 characters.")
    changes = {}
    current = None
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            current = None
        elif line.startswith("+++ "):
            path = line[4:].split("\t")[0]
            if path != "/dev/null":
                current = path.removeprefix("b/")
                changes.setdefault(current, {"added": 0, "removed": 0, "signals": []})
        elif line.startswith("--- "):
            path = line[4:].split("\t")[0]
            if path != "/dev/null":
                current = path.removeprefix("a/")
                changes.setdefault(current, {"added": 0, "removed": 0, "signals": []})
        elif current and (line.startswith("+") or line.startswith("-")):
            c = changes[current]
            c["added" if line[0] == "+" else "removed"] += 1
            for pattern, signal in [
                (r"\b(?:ALTER TABLE|DROP TABLE|CREATE TABLE|migration)\b", "schema"),
                (r"\b(?:auth|token|permission|jwt|password|authorize)\b", "security"),
                (r"\b(?:timeout|retry|cache|queue|concurrency)\b", "runtime"),
                (r"\b(?:def |function |export |interface |class |@(?:app\.|router\.))", "contract")
            ]:
                if re.search(pattern, line[1:], re.I) and signal not in c["signals"]:
                    c["signals"].append(signal)
    # A rename may be represented by both old and new paths; retain deletions as evidence.
    return changes

def validate_manifest(manifest):
    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be an object.")
    nodes, edges = manifest.get("nodes"), manifest.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list) or not 1 <= len(nodes) <= MAX_NODES or len(edges)>2000:
        raise ValueError("Manifest needs 1–200 nodes and up to 2,000 edges.")
    by_id = {}
    for node in nodes:
        if not isinstance(node, dict) or not isinstance(node.get("id"), str) or not node["id"].strip() or len(node["id"])>220:
            raise ValueError("Every node needs a nonempty id (max 220 characters).")
        if node["id"] in by_id:
            raise ValueError("Duplicate node id: " + node["id"])
        if not isinstance(node.get("paths", []), list) or any(not isinstance(p,str) for p in node.get("paths",[])):
            raise ValueError("Node paths must be an array of strings.")
        if not isinstance(node.get("criticality", 1), int) or not 1<=node.get("criticality",1)<=5:
            raise ValueError("Criticality must be an integer from 1–5.")
        if any(not isinstance(node.get(k,""),str) for k in ("label","kind")):
            raise ValueError("Node labels and kinds must be strings.")
        by_id[node["id"]] = node
    for e in edges:
        if not isinstance(e,dict) or not isinstance(e.get("source"),str) or not isinstance(e.get("target"),str) or e["source"] not in by_id or e["target"] not in by_id:
            raise ValueError("Every edge must reference known source and target ids.")
    return by_id, edges

def analyze(manifest, diff):
    nodes, edges = validate_manifest(manifest)
    changes = parse_diff(diff)
    direct = defaultdict(list)
    unmatched = []
    for path, info in changes.items():
        matched = False
        for id,n in nodes.items():
            if any(path == p or (p.endswith("/") and path.startswith(p)) for p in n.get("paths",[])):
                direct[id].append(path); matched=True
        if not matched:
            unmatched.append(path)
    reverse = defaultdict(set)
    for e in edges:
        reverse[e["target"]].add(e["source"])
    # Edges consumer -> provider. Propagate backwards, retaining shortest evidence chains.
    chains = {n: [n] for n in direct}
    q = deque(sorted(direct))
    while q:
        provider=q.popleft()
        for consumer in sorted(reverse[provider]):
            if consumer not in chains:
                chains[consumer] = [consumer] + chains[provider]
                q.append(consumer)
    result = []
    for id, node in nodes.items():
        chain = chains.get(id, [])
        depth = len(chain)-1 if chain else None
        files = direct.get(id, [])
        signals = sorted({s for f in files for s in changes[f]["signals"]})
        edits = sum(changes[f]["added"]+changes[f]["removed"] for f in files)
        # Explainable heuristic, not a calibrated failure probability.
        score = 0 if depth is None else min(100, max(1, 42 - 10*depth + 8*node.get("criticality",1) + min(18, edits) + 7*len(signals)))
        severity = "high" if score>=75 else "medium" if score>=45 else "low" if score else "unaffected"
        result.append({"id":id,"label":node.get("label",id),"kind":node.get("kind","service"),
                       "criticality":node.get("criticality",1),"paths":node.get("paths",[]),
                       "score":score,"severity":severity,"depth":depth,"chain":chain,"files":files,"signals":signals,
                       "recommendation": ("Review changed contracts and run focused tests." if depth==0 else "Run integration tests on dependency chain." if chain else "No mapped change path detected.")})
    result.sort(key=lambda n:(-n["score"],n["id"]))
    affected = [n for n in result if n["score"]]
    tests = [{"node":n["id"],"action":n["recommendation"],"evidence": " → ".join(n["chain"])} for n in affected]
    return {"nodes":result,"edges":edges,"changes":changes,"unmatched":unmatched,"summary":{
        "changed_files":len(changes),"direct":len(direct),"affected":len(affected),
        "high":sum(n["severity"]=="high" for n in result),"max_score":max((n["score"] for n in result),default=0)},
        "tests":tests,"limitations":["Risk scores are heuristics, not probabilities.","Unmapped files and missing dependencies may hide impacts.","No source code is executed."]}
