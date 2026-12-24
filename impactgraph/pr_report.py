"""Render an ImpactGraph pull request analysis from a trusted base manifest and a diff."""
import argparse
import json
from pathlib import Path
from .engine import analyze, MAX_DIFF
from .ai import explain
from .scan import scan

MARKER = "<!-- impactgraph-review:v1 -->"

def safe(value):
    """Neutralize Markdown formatting, mentions and HTML in untrusted strings."""
    text = str(value).replace("\n", " ").replace("\r", " ")
    # HTML character references render as literal text rather than active markup.
    mapping = {"&":"&amp;", "<":"&lt;", ">":"&gt;", "@":"&#64;", "|":"&#124;", "`":"&#96;",
               "[":"&#91;", "]":"&#93;", "(":"&#40;", ")":"&#41;", "*":"&#42;", "_":"&#95;",
               "~":"&#126;", "\\":"&#92;", "#":"&#35;", "!":"&#33;"}
    return "".join(mapping.get(ch, ch) for ch in text[:500])

def markdown(report):
    s=report["summary"]
    lines=[MARKER, "## ImpactGraph · change impact review", "",
           "Potential impacts inferred from the base branch's dependency map. Scores are review priorities, not failure probabilities.", "",
           "| Changed files | Directly changed | Affected components | High priority |",
           "| ---: | ---: | ---: | ---: |",
           f"| {s['changed_files']} | {s['direct']} | {s['affected']} | {s['high']} |", "",
           "### Review priorities", "",
           "| Component | Risk / 100 | Evidence chain (consumer → provider) |",
           "| --- | ---: | --- |"]
    impacted=[n for n in report["nodes"] if n["score"]]
    for n in impacted[:20]:
        lines.append(f"| {safe(n['label'])} | {n['score']} ({safe(n['severity'])}) | {safe(' → '.join(n['chain']))} |")
    if not impacted:lines.append("| No mapped impacts | — | — |")
    if len(impacted)>20:lines.extend(["",f"Showing 20 of {len(impacted)} impacted components. See JSON report."])
    lines.extend(["", "### Suggested validation", ""])
    for t in report["tests"][:20]:
        lines.append(f"- [ ] **{safe(t['node'])}** — {safe(t['action'])}")
    if not report["tests"]:lines.append("- No mapped tests recommended. Review coverage gaps.")
    if report["unmatched"]:
        lines.extend(["","### Unmapped changed files",""])
        lines.extend(f"- {safe(p)}" for p in report["unmatched"][:20])
        if len(report["unmatched"])>20:lines.append(f"- ...and {len(report['unmatched'])-20} more.")
    lines.extend(["","### Interpretation","",safe(report["explanation"]["text"]),"",
                  "Generated automatically from a trusted base-branch manifest. No pull request code was executed. Review required."])
    return "\n".join(lines)+"\n"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--diff",required=True,type=Path)
    p.add_argument("--manifest",type=Path,default=Path(".impactgraph.json"))
    p.add_argument("--scan-root",type=Path,default=Path("."))
    p.add_argument("--markdown",type=Path,default=Path("impactgraph-review.md"))
    p.add_argument("--json",type=Path,default=Path("impactgraph-report.json"))
    args=p.parse_args()
    if args.diff.stat().st_size>MAX_DIFF*4:
        p.error("Patch too large for bounded analysis. Split the PR or review manually.")
    diff=args.diff.read_text(encoding="utf-8",errors="replace")
    try:
        manifest=json.loads(args.manifest.read_text()) if args.manifest.exists() else scan(args.scan_root)
        report=analyze(manifest,diff)
    except (ValueError,OSError) as e:p.error(str(e))
    report["explanation"]=explain(report,False)
    args.markdown.write_text(markdown(report),encoding="utf-8")
    args.json.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(f"ImpactGraph: {report['summary']['affected']} potentially affected components.")
if __name__=="__main__":main()
